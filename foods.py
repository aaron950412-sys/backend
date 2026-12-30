"""食物搜尋與自訂食物。"""
from typing import Literal

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from auth import current_user
from database import get_db
from models import Food, User

router = APIRouter(prefix="/api/foods", tags=["食物"])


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
def search(q: str = "", category: Category | None = None, user: User = Depends(current_user), db: Session = Depends(get_db)):
    query = select(Food).where(or_(Food.user_id.is_(None), Food.user_id == user.user_id))
    if category:
        query = query.where(Food.category == category)
    if q.strip():
        query = query.where(Food.food_name.contains(q.strip(), autoescape=True))
    # 自訂食物排前面
    query = query.order_by(Food.user_id.is_(None), Food.food_id).limit(100)
    return [to_response(food) for food in db.scalars(query)]


@router.post("", status_code=201)
def create(data: FoodData, user: User = Depends(current_user), db: Session = Depends(get_db)):
    food = Food(user_id=user.user_id, source="使用者自訂", **data.model_dump())
    db.add(food)
    db.commit()
    return to_response(food)
