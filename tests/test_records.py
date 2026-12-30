"""食物、飲食紀錄、每日收支測試。"""
from datetime import timedelta

import pytest
from sqlalchemy import func, select

from calories import macro_targets
from clock import today
from models import DietRecord, Food
from seed import import_foods

TODAY = today().isoformat()


@pytest.fixture(autouse=True)
def seeded(db_factory):
    with db_factory() as db:
        import_foods(db)


def register(client, email):
    res = client.post("/api/auth/register", json={"email": email, "password": "password123"})
    return {"Authorization": f"Bearer {res.json()['token']}"}


@pytest.fixture
def me(client):
    return register(client, "a@example.com")


@pytest.fixture
def other(client):
    return register(client, "b@example.com")


def rice(client, headers):
    return client.get("/api/foods", params={"q": "白飯"}, headers=headers).json()[0]


def add(client, headers, **change):
    data = {"date": TODAY, "meal_type": "lunch", "food_id": rice(client, headers)["food_id"], "servings": 1}
    return client.post("/api/records", json={**data, **change}, headers=headers)


def summary(client, headers, day=TODAY):
    return client.get("/api/records", params={"date": day}, headers=headers).json()


def test_import_twice_does_not_duplicate(db_factory):
    with db_factory() as db:
        count = import_foods(db)
        assert db.scalar(select(func.count()).select_from(Food)) == count >= 300


def test_search_treats_wildcards_as_text(client, me):
    found = client.get("/api/foods", params={"q": "%"}, headers=me).json()
    assert all("%" in food["food_name"] for food in found)  # 不是「全部都符合」


def test_filter_by_category(client, me):
    drinks = client.get("/api/foods", params={"category": "飲料"}, headers=me).json()
    assert drinks and all(food["category"] == "飲料" for food in drinks)
    assert not any("全糖" in food["food_name"] for food in drinks)
    both = client.get("/api/foods", params={"category": "主食", "q": "飯"}, headers=me).json()
    assert [food["food_name"] for food in both][:3] == ["白飯", "糙米飯", "御飯糰"]
    assert client.get("/api/foods", params={"category": "x"}, headers=me).status_code == 422


def test_custom_food_is_private(client, me, other):
    data = {"food_name": "阿嬤的滷味", "serving_unit": "1份", "kcal_per_unit": 300}
    food = client.post("/api/foods", json=data, headers=me).json()
    assert food["custom"]
    assert client.get("/api/foods", params={"q": "阿嬤"}, headers=other).json() == []
    assert add(client, other, food_id=food["food_id"]).status_code == 404
    assert add(client, me, food_id=food["food_id"]).status_code == 201


def test_totals_and_remaining(client, me):
    assert summary(client, me)["target_kcal"] is None
    client.put("/api/profile", headers=me, json={
        "gender": "female", "birth_date": "2004-05-01", "height": 160, "weight": 55,
        "activity_level": "light", "goal_type": "lose",
    })
    add(client, me, servings=1.5)
    add(client, me, meal_type="dinner")
    data = summary(client, me)
    assert data["total_kcal"] == 700 and data["protein"] == 15
    assert data["macro_targets"]["protein"] == round(data["target_kcal"] * 0.2 / 4)
    assert data["remaining_kcal"] == data["target_kcal"] - 700
    add(client, me, servings=10)
    assert summary(client, me)["remaining_kcal"] < 0


def test_change_and_delete(client, me, db_factory):
    item = add(client, me).json()["item_id"]
    res = client.put(f"/api/records/items/{item}", json={"meal_type": "dinner", "servings": 2}, headers=me)
    assert res.status_code == 204
    changed = summary(client, me)["items"][0]
    assert (changed["meal_type"], changed["kcal"]) == ("dinner", 560)
    assert client.delete(f"/api/records/items/{item}", headers=me).status_code == 204
    assert summary(client, me)["items"] == []
    with db_factory() as db:
        assert db.scalar(select(func.count()).select_from(DietRecord)) == 0


def test_cannot_touch_other_users_records(client, me, other):
    item = add(client, me).json()["item_id"]
    change = {"meal_type": "lunch", "servings": 3}
    assert client.put(f"/api/records/items/{item}", json=change, headers=other).status_code == 404
    assert client.delete(f"/api/records/items/{item}", headers=other).status_code == 404
    assert summary(client, other)["items"] == []
    assert summary(client, me)["total_kcal"] == 280


@pytest.mark.parametrize("change", [
    {"servings": 0}, {"servings": -1}, {"meal_type": "x"},
    {"date": (today() + timedelta(days=1)).isoformat()},
])
def test_rejects_bad_input(client, me, change):
    assert add(client, me, **change).status_code == 422


def test_requires_login(client):
    assert client.get("/api/foods").status_code == 401
    assert client.get("/api/records", params={"date": TODAY}).status_code == 401


def test_macro_targets():
    assert macro_targets(2000) == {"protein": 100, "fat": 67, "carbs": 250}
