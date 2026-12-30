"""個人資料與建議熱量測試。"""
from datetime import date, timedelta

import pytest
from sqlalchemy import func, select

import profiles
from clock import today
from calories import age_on, estimate
from models import Goal

DATA = {
    "gender": "male", "birth_date": "2000-01-01", "height": 175, "weight": 70,
    "activity_level": "moderate", "goal_type": "maintain",
}


@pytest.fixture
def headers(client):
    res = client.post("/api/auth/register", json={"email": "p@example.com", "password": "password123"})
    return {"Authorization": f"Bearer {res.json()['token']}"}


@pytest.mark.parametrize("goal_type,expected", [("lose", 2094), ("maintain", 2594), ("gain", 2894)])
def test_male_estimate(goal_type, expected):
    # BMR = 700 + 1093.75 - 125 + 5 = 1673.75；TDEE = 1673.75 * 1.55 = 2594
    result = estimate("male", 25, 175, 70, "moderate", goal_type)
    assert result["bmr"] == 1674 and result["tdee"] == 2594
    assert result["suggested_kcal"] == expected


@pytest.mark.parametrize("gender,floor", [("female", 1200), ("male", 1500)])
def test_minimum_kcal(gender, floor):
    result = estimate(gender, 60, 150, 40, "sedentary", "lose")
    assert result["suggested_kcal"] == floor and result["floor_applied"]


def test_age_before_and_after_birthday():
    assert age_on(date(2000, 6, 15), date(2026, 6, 14)) == 25
    assert age_on(date(2000, 6, 15), date(2026, 6, 15)) == 26


def test_requires_login(client):
    assert client.get("/api/profile").status_code == 401
    assert client.put("/api/profile", json=DATA).status_code == 401


def test_save_and_read(client, headers):
    assert client.get("/api/profile", headers=headers).json() is None
    saved = client.put("/api/profile", json=DATA, headers=headers).json()
    assert client.get("/api/profile", headers=headers).json() == saved
    assert saved["suggested_kcal"] > 0


def test_same_day_overwrites_next_day_keeps_history(client, headers, db_factory, monkeypatch):
    def count():
        with db_factory() as db:
            return db.scalar(select(func.count()).select_from(Goal))

    client.put("/api/profile", json=DATA, headers=headers)
    client.put("/api/profile", json={**DATA, "weight": 69}, headers=headers)
    assert count() == 1
    tomorrow = today() + timedelta(days=1)
    monkeypatch.setattr(profiles, "today", lambda: tomorrow)
    latest = client.put("/api/profile", json={**DATA, "weight": 68}, headers=headers).json()
    assert count() == 2
    assert client.get("/api/profile", headers=headers).json() == latest


@pytest.mark.parametrize("change", [
    {"birth_date": "2020-01-01"}, {"height": 50}, {"weight": 500}, {"gender": "x"}, {"goal_type": "x"},
])
def test_rejects_bad_input(client, headers, change):
    assert client.put("/api/profile", json={**DATA, **change}, headers=headers).status_code == 422
