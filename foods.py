"""食物搜尋與自訂食物。"""
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from auth import current_user
from database import get_db
from models import Food, RecordItem, User

router = APIRouter(prefix="/api/foods", tags=["食物"])

PAGE_SIZE = 100


Category = Literal["主食", "肉類海鮮", "蛋豆", "蔬菜", "水果", "便當外食", "飲料", "其他"]


class FoodData(BaseModel):
    category: Category = "其他"
    food_name: str = Field(max_length=100)
    serving_unit: str = Field(max_length=50)
    kcal_per_unit: float = Field(ge=0, le=5000)
    protein: float = Field(default=0, ge=0, le=500)
    fat: float = Field(default=0, ge=0, le=500)
    carbs: float = Field(default=0, ge=0, le=1000)

    @field_validator("food_name", "serving_unit")
    @classmethod
    def not_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("不可空白")
        return value.strip()


def to_response(food: Food) -> dict:
    return {
        "food_id": food.food_id,
        "food_name": food.food_name,
        "category": food.category,
        "serving_unit": food.serving_unit,
        "kcal_per_unit": food.kcal_per_unit,
        "protein": food.protein,
        "fat": food.fat,
        "carbs": food.carbs,
        "source": food.source,
        "custom": food.user_id is not None,
    }


@router.get("")
def search(q: str = "", category: Category | None = None, offset: int = Query(0, ge=0), user: User = Depends(current_user), db: Session = Depends(get_db)):
    query = select(Food).where(or_(Food.user_id.is_(None), Food.user_id == user.user_id))
    if category:
        query = query.where(Food.category == category)
    if q.strip():
        query = query.where(Food.food_name.contains(q.strip(), autoescape=True))
    # 自訂食物排前面
    query = query.order_by(Food.user_id.is_(None), Food.food_id).offset(offset).limit(PAGE_SIZE)
    return [to_response(food) for food in db.scalars(query)]


@router.post("", status_code=201)
def create(data: FoodData, user: User = Depends(current_user), db: Session = Depends(get_db)):
    food = Food(user_id=user.user_id, source="使用者自訂", **data.model_dump())
    db.add(food)
    db.commit()
    return to_response(food)


def own_food(db: Session, user: User, food_id: int) -> Food:
    """只能改自己新增的食物，系統食物不行。"""
    food = db.get(Food, food_id)
    if not food or food.user_id != user.user_id:
        raise HTTPException(404, "找不到這個自訂食物")
    return food


@router.put("/{food_id}")
def update(food_id: int, data: FoodData, user: User = Depends(current_user), db: Session = Depends(get_db)):
    food = own_food(db, user, food_id)
    for name, value in data.model_dump().items():
        setattr(food, name, value)
    db.commit()  # 已經記錄的熱量存在紀錄裡，不會跟著改變
    return to_response(food)


@router.delete("/{food_id}", status_code=204)
def remove(food_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    food = own_food(db, user, food_id)
    if db.scalar(select(RecordItem.item_id).where(RecordItem.food_id == food_id).limit(1)):
        raise HTTPException(409, "這個食物已經用在飲食紀錄裡，請先刪除那些紀錄")
    db.delete(food)
    db.commit()
