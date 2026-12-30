"""自訂食物修改刪除、分頁、體重同步、目標檢查、登入次數限制。"""
import pytest

from clock import today
from seed import import_foods

TODAY = today().isoformat()
PROFILE = {"gender": "female", "birth_date": "2000-01-01", "height": 165, "weight": 60,
           "activity_level": "light", "goal_type": "lose"}
FOOD = {"food_name": "媽媽的滷肉", "serving_unit": "1份", "kcal_per_unit": 300}


def register(client, email="a@example.com"):
    res = client.post("/api/auth/register", json={"email": email, "password": "password123"})
    return {"Authorization": f"Bearer {res.json()['token']}"}


@pytest.fixture
def me(client):
    return register(client)


def profile(client, me):
    return client.get("/api/profile", headers=me).json()


def test_food_pages_cover_everything_once(client, me, db_factory):
    with db_factory() as db:
        total = import_foods(db)
    ids, offset = [], 0
    while page := client.get("/api/foods", params={"offset": offset}, headers=me).json():
        ids += [f["food_id"] for f in page]
        offset += len(page)
    assert len(ids) == len(set(ids)) == total


def test_edit_and_delete_own_food(client, me):
    food_id = client.post("/api/foods", json=FOOD, headers=me).json()["food_id"]
    url = f"/api/foods/{food_id}"
    other = register(client, "b@example.com")
    assert client.put(url, json=FOOD, headers=other).status_code == 404
    assert client.delete(url, headers=other).status_code == 404
    assert client.put(url, json={**FOOD, "kcal_per_unit": 350}, headers=me).json()["kcal_per_unit"] == 350
    assert client.delete(url, headers=me).status_code == 204


def test_used_food_cannot_be_deleted_and_history_keeps_kcal(client, me):
    food_id = client.post("/api/foods", json=FOOD, headers=me).json()["food_id"]
    client.post("/api/records", json={"date": TODAY, "meal_type": "lunch", "food_id": food_id, "servings": 1}, headers=me)
    client.put(f"/api/foods/{food_id}", json={**FOOD, "kcal_per_unit": 999}, headers=me)
    assert client.delete(f"/api/foods/{food_id}", headers=me).status_code == 409
    assert client.get("/api/records", params={"date": TODAY}, headers=me).json()["total_kcal"] == 300


def test_system_food_cannot_be_changed(client, me, db_factory):
    with db_factory() as db:
        import_foods(db)
    food_id = client.get("/api/foods", headers=me).json()[0]["food_id"]
    assert client.put(f"/api/foods/{food_id}", json=FOOD, headers=me).status_code == 404
    assert client.delete(f"/api/foods/{food_id}", headers=me).status_code == 404


def test_latest_weight_updates_profile(client, me):
    before = client.put("/api/profile", json=PROFILE, headers=me).json()["suggested_kcal"]
    client.put("/api/weights", json={"date": "2020-01-01", "weight": 90}, headers=me)
    assert profile(client, me)["weight"] == 60  # 補記舊日期不影響目前體重
    client.put("/api/weights", json={"date": TODAY, "weight": 55}, headers=me)
    after = profile(client, me)
    assert after["weight"] == 55 and after["suggested_kcal"] < before
    client.delete(f"/api/weights/{TODAY}", headers=me)  # 刪掉後回到前一筆
    assert profile(client, me)["weight"] == 90


@pytest.mark.parametrize("goal, target", [("lose", 70), ("gain", 50)])
def test_target_weight_must_match_goal(client, me, goal, target):
    data = {**PROFILE, "goal_type": goal, "target_weight": target}
    assert client.put("/api/profile", json=data, headers=me).status_code == 422


def test_too_many_wrong_passwords_locks_login(client, me):
    wrong = {"email": "a@example.com", "password": "wrong-password"}
    for _ in range(5):
        assert client.post("/api/auth/login", json=wrong).status_code == 401
    right = {**wrong, "password": "password123"}
    assert client.post("/api/auth/login", json=right).status_code == 429


def test_demo_account_has_a_week_of_data_and_is_not_overwritten(client, db_factory):
    import demo
    with db_factory() as db:
        import_foods(db)
        assert demo.create(db, "demo@example.com", "password123")
        assert not demo.create(db, "demo@example.com", "another-password")
    res = client.post("/api/auth/login", json={"email": "demo@example.com", "password": "password123"})
    me = {"Authorization": f"Bearer {res.json()['token']}"}
    assert len(client.get("/api/weights", headers=me).json()) == 7
    assert profile(client, me)["weight"] == 58.5
    assert client.get("/api/records", params={"date": TODAY}, headers=me).json()["total_kcal"] > 0
