"""飲食紀錄與每日熱量收支。"""
from datetime import date
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from clock import today
from auth import current_user
from calories import macro_targets
from database import get_db
from models import DietRecord, Food, Goal, RecordItem, User

router = APIRouter(prefix="/api/records", tags=["飲食紀錄"])

MealType = Literal["breakfast", "lunch", "dinner", "snack"]
Servings = Field(gt=0, le=100)


class NewItem(BaseModel):
    date: date
    meal_type: MealType
    food_id: int
    servings: float = Servings


class ItemChange(BaseModel):
    meal_type: MealType
    servings: float = Servings


def check_date(day: date) -> None:
    if not date(2000, 1, 1) <= day <= today():
        raise HTTPException(422, "只能記錄今天或以前的飲食")


def get_record(db: Session, user: User, day: date, meal_type: str) -> DietRecord:
    """取得某天某餐的紀錄，沒有就建立。"""
    record = db.scalar(select(DietRecord).where(
        DietRecord.user_id == user.user_id,
        DietRecord.record_date == day,
        DietRecord.meal_type == meal_type,
    ))
    if not record:
        record = DietRecord(user_id=user.user_id, record_date=day, meal_type=meal_type)
        db.add(record)
        db.flush()
    return record


def set_amounts(item: RecordItem, food: Food, servings: float) -> None:
    item.servings = servings
    item.kcal = food.kcal_per_unit * servings
    item.protein = food.protein * servings
    item.fat = food.fat * servings
    item.carbs = food.carbs * servings


def own_item(db: Session, user: User, item_id: int) -> tuple[RecordItem, DietRecord]:
    item = db.get(RecordItem, item_id)
    record = db.get(DietRecord, item.record_id) if item else None
    if not record or record.user_id != user.user_id:
        raise HTTPException(404, "找不到這筆紀錄")
    return item, record


def delete_if_empty(db: Session, record: DietRecord) -> None:
    db.flush()
    if not db.scalar(select(RecordItem.item_id).where(RecordItem.record_id == record.record_id).limit(1)):
        db.delete(record)


def target_for(db: Session, user: User, day: date) -> int | None:
    """那一天適用的建議熱量；比第一次設定還早的日期用第一次的設定。"""
    goals = select(Goal.suggested_kcal).where(Goal.user_id == user.user_id)
    return (
        db.scalar(goals.where(Goal.start_date <= day).order_by(Goal.start_date.desc()).limit(1))
        or db.scalar(goals.order_by(Goal.start_date).limit(1))
    )


@router.get("")
def day_summary(date: date, user: User = Depends(current_user), db: Session = Depends(get_db)):
    rows = db.execute(
        select(RecordItem, DietRecord.meal_type, Food)
        .join(DietRecord, DietRecord.record_id == RecordItem.record_id)
        .join(Food, Food.food_id == RecordItem.food_id)
        .where(DietRecord.user_id == user.user_id, DietRecord.record_date == date)
        .order_by(RecordItem.item_id)
    ).all()
    items = [{
        "item_id": item.item_id,
        "meal_type": meal_type,
        "food_name": food.food_name,
        "serving_unit": food.serving_unit,
        "servings": item.servings,
        "kcal": round(item.kcal),
    } for item, meal_type, food in rows]
    total = round(sum(item.kcal for item, _, _ in rows))
    target = target_for(db, user, date)
    return {
        "date": date,
        "items": items,
        "total_kcal": total,
        "protein": round(sum(item.protein for item, _, _ in rows), 1),
        "fat": round(sum(item.fat for item, _, _ in rows), 1),
        "carbs": round(sum(item.carbs for item, _, _ in rows), 1),
        "target_kcal": target,
        "macro_targets": None if target is None else macro_targets(target),
        "remaining_kcal": None if target is None else target - total,
    }


@router.post("", status_code=201)
def add_item(data: NewItem, user: User = Depends(current_user), db: Session = Depends(get_db)):
    check_date(data.date)
    food = db.get(Food, data.food_id)
    if not food or food.user_id not in (None, user.user_id):
        raise HTTPException(404, "找不到這個食物")
    record = get_record(db, user, data.date, data.meal_type)
    item = RecordItem(record_id=record.record_id, food_id=food.food_id)
    set_amounts(item, food, data.servings)
    db.add(item)
    db.commit()
    return {"item_id": item.item_id}


@router.put("/items/{item_id}", status_code=204)
def change_item(item_id: int, data: ItemChange, user: User = Depends(current_user), db: Session = Depends(get_db)):
    item, record = own_item(db, user, item_id)
    ratio = data.servings / item.servings  # 依原本記錄的數值等比例調整
    item.servings = data.servings
    item.kcal *= ratio
    item.protein *= ratio
    item.fat *= ratio
    item.carbs *= ratio
    if data.meal_type != record.meal_type:
        item.record_id = get_record(db, user, record.record_date, data.meal_type).record_id
        delete_if_empty(db, record)
    db.commit()


@router.delete("/items/{item_id}", status_code=204)
def delete_item(item_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    item, record = own_item(db, user, item_id)
    db.delete(item)
    delete_if_empty(db, record)
    db.commit()
