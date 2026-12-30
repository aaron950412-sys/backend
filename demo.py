"""建立示範用的測試帳號和最近 7 天的資料。

用法：python demo.py <email> <密碼>
帳號已經存在時不做任何事，不會覆蓋既有資料。
"""
import sys
from datetime import timedelta

from sqlalchemy import select

import profiles
import records
import weights
from auth import RegisterData, register
from clock import today
from database import Base, SessionLocal, engine
from models import Food, User

MEALS = [
    [("breakfast", "蛋餅"), ("breakfast", "無糖豆漿"), ("lunch", "雞腿便當"), ("dinner", "燙青菜"), ("dinner", "滷肉飯")],
    [("breakfast", "白吐司"), ("breakfast", "全脂鮮奶"), ("lunch", "牛肉麵"), ("dinner", "雞胸肉"), ("dinner", "糙米飯")],
    [("breakfast", "御飯糰"), ("lunch", "水餃"), ("dinner", "鮭魚"), ("dinner", "白飯"), ("snack", "香蕉")],
]


def create(db, email: str, password: str) -> bool:
    data = RegisterData(email=email, password=password)
    if db.scalar(select(User).where(User.email == data.email)):
        return False
    register(data, db)
    user = db.scalar(select(User).where(User.email == data.email))
    profiles.save_profile(profiles.ProfileData(
        gender="female", birth_date="2004-03-15", height=163, weight=58.5, target_weight=54,
        activity_level="light", goal_type="lose"), user, db)
    foods = {f.food_name: f.food_id for f in db.scalars(select(Food).where(Food.user_id.is_(None)))}
    for back in range(6, -1, -1):
        day = today() - timedelta(days=back)
        for meal, name in MEALS[back % len(MEALS)]:
            records.add_item(records.NewItem(date=day, meal_type=meal, food_id=foods[name], servings=1), user, db)
        weights.save(weights.WeightData(date=day, weight=round(58.5 + back * 0.15, 1)), user, db)
    return True


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    Base.metadata.create_all(engine)
    with SessionLocal() as db:
        print("已建立示範帳號" if create(db, sys.argv[1], sys.argv[2]) else "帳號已經存在，沒有變更")
