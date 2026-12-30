"""體重紀錄。"""
import datetime as dt

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from auth import current_user
from clock import today
from database import get_db
from models import User, WeightLog

router = APIRouter(prefix="/api/weights", tags=["體重"])


class WeightData(BaseModel):
    date: dt.date
    weight: float = Field(ge=30, le=300)


def find(db: Session, user: User, day: dt.date) -> WeightLog | None:
    return db.scalar(select(WeightLog).where(WeightLog.user_id == user.user_id, WeightLog.log_date == day))


def upsert(db: Session, user: User, day: dt.date, weight: float) -> None:
    """同一天只留一筆。呼叫的人負責 commit。"""
    log = find(db, user, day)
    if not log:
        log = WeightLog(user_id=user.user_id, log_date=day)
        db.add(log)
    log.weight = weight


def history(db: Session, user: User, start: dt.date | None = None, end: dt.date | None = None) -> list[dict]:
    query = select(WeightLog).where(WeightLog.user_id == user.user_id)
    if start:
        query = query.where(WeightLog.log_date >= start)
    if end:
        query = query.where(WeightLog.log_date <= end)
    return [{"date": log.log_date, "weight": log.weight} for log in db.scalars(query.order_by(WeightLog.log_date))]


@router.get("")
def read(user: User = Depends(current_user), db: Session = Depends(get_db)):
    return history(db, user)


@router.put("", status_code=204)
def save(data: WeightData, user: User = Depends(current_user), db: Session = Depends(get_db)):
    if not dt.date(2000, 1, 1) <= data.date <= today():
        raise HTTPException(422, "只能記錄今天或以前的體重")
    upsert(db, user, data.date, data.weight)
    db.commit()


@router.delete("/{day}", status_code=204)
def remove(day: dt.date, user: User = Depends(current_user), db: Session = Depends(get_db)):
    log = find(db, user, day)
    if not log:
        raise HTTPException(404, "找不到這筆紀錄")
    db.delete(log)
    db.commit()
