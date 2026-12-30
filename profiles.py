"""個人資料與目標。"""
from datetime import date
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

import weights
from auth import current_user
from calories import age_on, estimate, macro_targets
from clock import today
from database import get_db
from models import Goal, User

router = APIRouter(prefix="/api/profile", tags=["個人資料"])


class ProfileData(BaseModel):
    gender: Literal["female", "male"]
    birth_date: date
    height: float = Field(ge=100, le=250)  # 公分
    weight: float = Field(ge=30, le=300)   # 公斤
    target_weight: float | None = Field(default=None, ge=30, le=300)
    activity_level: Literal["sedentary", "light", "moderate", "active", "very_active"]
    goal_type: Literal["lose", "maintain", "gain"]


def latest_goal(db: Session, user: User) -> Goal | None:
    return db.scalar(
        select(Goal).where(Goal.user_id == user.user_id).order_by(Goal.start_date.desc()).limit(1)
    )


def to_response(user: User, goal: Goal) -> dict:
    result = estimate(
        user.gender, age_on(user.birth_date, goal.start_date),
        goal.height, goal.weight, goal.activity_level, goal.goal_type,
    )
    return {
        "gender": user.gender,
        "birth_date": user.birth_date,
        "height": goal.height,
        "weight": goal.weight,
        "target_weight": goal.target_weight,
        "activity_level": goal.activity_level,
        "goal_type": goal.goal_type,
        "start_date": goal.start_date,
        **result,
        "suggested_kcal": goal.suggested_kcal,
        "macro_targets": macro_targets(goal.suggested_kcal),
    }


@router.get("")
def read_profile(user: User = Depends(current_user), db: Session = Depends(get_db)):
    goal = latest_goal(db, user)
    return to_response(user, goal) if goal else None


@router.put("")
def save_profile(data: ProfileData, user: User = Depends(current_user), db: Session = Depends(get_db)):
    day = today()
    age = age_on(data.birth_date, day)
    if not 18 <= age <= 100:
        raise HTTPException(422, "年齡需在 18 到 100 歲之間")
    if data.target_weight:
        if data.goal_type == "lose" and data.target_weight > data.weight:
            raise HTTPException(422, "目標是減脂，目標體重不能比現在重")
        if data.goal_type == "gain" and data.target_weight < data.weight:
            raise HTTPException(422, "目標是增肌，目標體重不能比現在輕")

    user.gender = data.gender
    user.birth_date = data.birth_date

    # 同一天重複儲存就覆蓋，不同天則保留歷史紀錄
    goal = latest_goal(db, user)
    if not goal or goal.start_date != day:
        goal = Goal(user_id=user.user_id, start_date=day)
        db.add(goal)
    goal.height = data.height
    goal.weight = data.weight
    goal.target_weight = data.target_weight
    goal.activity_level = data.activity_level
    goal.goal_type = data.goal_type
    goal.suggested_kcal = estimate(
        data.gender, age, data.height, data.weight, data.activity_level, data.goal_type
    )["suggested_kcal"]
    weights.upsert(db, user, day, data.weight)  # 同時記到體重紀錄
    db.commit()
    return to_response(user, goal)
