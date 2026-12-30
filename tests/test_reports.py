"""體重紀錄、統計報表、PDF 測試。"""
from datetime import timedelta

import pytest

from clock import today
from seed import import_foods

TODAY = today()


def day(offset):
    return (TODAY - timedelta(days=offset)).isoformat()


def register(client, email):
    res = client.post("/api/auth/register", json={"email": email, "password": "password123"})
    return {"Authorization": f"Bearer {res.json()['token']}"}


@pytest.fixture
def me(client, db_factory):
    with db_factory() as db:
        import_foods(db)
    return register(client, "a@example.com")


PROFILE = {
    "gender": "female", "birth_date": "2004-05-01", "height": 160, "weight": 55,
    "activity_level": "light", "goal_type": "maintain",
}


def eat(client, headers, offset, servings):
    food = client.get("/api/foods", params={"q": "白飯"}, headers=headers).json()[0]
    res = client.post("/api/records", headers=headers, json={
        "date": day(offset), "meal_type": "lunch", "food_id": food["food_id"], "servings": servings,
    })
    assert res.status_code == 201


def report(client, headers, start=6, end=0, path="summary"):
    return client.get(f"/api/reports/{path}", params={"start": day(start), "end": day(end)}, headers=headers)


def test_weight_add_overwrite_delete_and_privacy(client, me):
    for offset, weight in [(1, 56), (0, 55.5), (0, 55)]:
        assert client.put("/api/weights", json={"date": day(offset), "weight": weight}, headers=me).status_code == 204
    assert client.get("/api/weights", headers=me).json() == [
        {"date": day(1), "weight": 56}, {"date": day(0), "weight": 55},
    ]
    other = register(client, "b@example.com")
    assert client.get("/api/weights", headers=other).json() == []
    assert client.delete(f"/api/weights/{day(0)}", headers=other).status_code == 404
    assert client.delete(f"/api/weights/{day(0)}", headers=me).status_code == 204
    assert len(client.get("/api/weights", headers=me).json()) == 1


def test_weight_rejects_future_and_out_of_range(client, me):
    assert client.put("/api/weights", json={"date": day(-1), "weight": 55}, headers=me).status_code == 422
    assert client.put("/api/weights", json={"date": day(0), "weight": 5}, headers=me).status_code == 422


def test_saving_profile_logs_weight(client, me):
    client.put("/api/profile", json=PROFILE, headers=me)
    assert client.get("/api/weights", headers=me).json() == [{"date": day(0), "weight": 55}]


def test_summary_averages_and_target(client, me):
    client.put("/api/profile", json=PROFILE, headers=me)
    target = client.get("/api/profile", headers=me).json()["suggested_kcal"]
    eat(client, me, 0, target / 280)  # 剛好達標
    eat(client, me, 2, 1)             # 280 大卡，未達標
    eat(client, me, 7, 2)             # 落在前一期
    data = report(client, me).json()
    assert len(data["days"]) == 7
    assert data["days_recorded"] == 2 and data["days_on_target"] == 1
    assert data["avg_kcal"] == round((target + 280) / 2)
    assert data["previous"]["avg_kcal"] == 560


def test_empty_summary_and_pdf(client, me):
    data = report(client, me).json()
    assert data["avg_kcal"] is None and data["days_recorded"] == 0
    assert report(client, me, path="pdf").content.startswith(b"%PDF")


def test_pdf_with_data(client, me):
    client.put("/api/profile", json=PROFILE, headers=me)
    client.put("/api/weights", json={"date": day(3), "weight": 56}, headers=me)
    eat(client, me, 0, 1)
    res = report(client, me, path="pdf")
    assert res.headers["content-type"] == "application/pdf" and res.content.startswith(b"%PDF")


@pytest.mark.parametrize("start,end", [(0, 1), (200, 0)])
def test_rejects_bad_range(client, me, start, end):
    assert report(client, me, start, end).status_code == 422


def test_requires_login(client):
    for path in ("/api/weights", f"/api/reports/summary?start={day(1)}&end={day(0)}",
                 f"/api/reports/pdf?start={day(1)}&end={day(0)}"):
        assert client.get(path).status_code == 401
