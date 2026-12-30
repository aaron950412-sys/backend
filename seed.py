"""把 data/foods.csv 匯入系統食物。可以重複執行：同名的會更新，不會重複新增。"""
import csv
from datetime import date
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from database import Base, SessionLocal, engine
from models import Food

CSV_PATH = Path(__file__).parent / "data" / "foods.csv"
NUMBERS = ("kcal_per_unit", "protein", "fat", "carbs")


def import_foods(db: Session, path: Path = CSV_PATH) -> int:
    existing = {food.food_name: food for food in db.scalars(select(Food).where(Food.user_id.is_(None)))}
    with path.open(encoding="utf-8-sig", newline="") as file:
        rows = list(csv.DictReader(file))
    for row in rows:
        food = existing.get(row["food_name"])
        if not food:
            food = existing[row["food_name"]] = Food(food_name=row["food_name"])
            db.add(food)
        food.category = row["category"]
        food.serving_unit = row["serving_unit"]
        for name in NUMBERS:
            setattr(food, name, float(row[name]))
        food.source = row["source"]
        food.checked_date = date.fromisoformat(row["checked_date"]) if row["checked_date"] else None
    db.commit()
    return len(rows)


if __name__ == "__main__":
    Base.metadata.create_all(engine)
    with SessionLocal() as db:
        print("匯入食物筆數：", import_foods(db))
