"""統計報表與 PDF 匯出。"""
from datetime import date, timedelta

from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy import func, select
from sqlalchemy.orm import Session

import profiles
import weights
from auth import current_user
from database import get_db
from models import DietRecord, Goal, RecordItem, User
from pdf import build_pdf

router = APIRouter(prefix="/api/reports", tags=["報表"])

MAX_DAYS = 92
TOLERANCE = 0.1  # 攝取量在建議熱量 ±10% 內算達標


def check_range(start: date, end: date) -> int:
    length = (end - start).days + 1
    if not 1 <= length <= MAX_DAYS or start.year < 2000 or end.year > 2100:
        raise HTTPException(422, f"日期區間需為 1 到 {MAX_DAYS} 天")
    return length


def daily_totals(db: Session, user: User, start: date, end: date) -> list[dict]:
    """區間內的每一天；沒有紀錄的日子 recorded 為 False。"""
    rows = db.execute(
        select(
            DietRecord.record_date,
            func.sum(RecordItem.kcal), func.sum(RecordItem.protein),
            func.sum(RecordItem.fat), func.sum(RecordItem.carbs),
        )
        .join(RecordItem, RecordItem.record_id == DietRecord.record_id)
        .where(DietRecord.user_id == user.user_id, DietRecord.record_date.between(start, end))
        .group_by(DietRecord.record_date)
    ).all()
    found = {row[0]: row[1:] for row in rows}
    goals = db.execute(
        select(Goal.start_date, Goal.suggested_kcal).where(Goal.user_id == user.user_id).order_by(Goal.start_date)
    ).all()

    days = []
    day = start
    while day <= end:
        kcal, protein, fat, carbs = found.get(day, (0, 0, 0, 0))
        # 那一天適用的目標；比第一次設定還早的日期用第一次的設定
        earlier = [target for since, target in goals if since <= day]
        target = earlier[-1] if earlier else (goals[0][1] if goals else None)
        days.append({
            "date": day, "recorded": day in found, "kcal": round(kcal),
            "protein": round(protein, 1), "fat": round(fat, 1), "carbs": round(carbs, 1),
            "target": target,
        })
        day += timedelta(days=1)
    return days


def averages(days: list[dict]) -> dict:
    """平均只算有紀錄的日子，沒記錄不等於沒吃。"""
    recorded = [d for d in days if d["recorded"]]
    with_target = [d for d in recorded if d["target"]]

    def mean(key: str, digits: int = 0):
        if not recorded:
            return None
        value = sum(d[key] for d in recorded) / len(recorded)
        return round(value, digits) if digits else round(value)

    return {
        "days_recorded": len(recorded),
        "avg_kcal": mean("kcal"),
        "avg_protein": mean("protein", 1),
        "avg_fat": mean("fat", 1),
        "avg_carbs": mean("carbs", 1),
        "days_with_target": len(with_target),
        "days_on_target": sum(abs(d["kcal"] - d["target"]) <= d["target"] * TOLERANCE for d in with_target),
    }


def build_summary(db: Session, user: User, start: date, end: date) -> dict:
    length = check_range(start, end)
    days = daily_totals(db, user, start, end)
    previous = daily_totals(db, user, start - timedelta(days=length), start - timedelta(days=1))
    return {
        "start": start,
        "end": end,
        "days": days,
        **averages(days),
        "previous": averages(previous),
        "weights": weights.history(db, user, start, end),
    }


@router.get("/summary")
def summary(start: date, end: date, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return build_summary(db, user, start, end)


@router.get("/pdf")
def pdf(start: date, end: date, user: User = Depends(current_user), db: Session = Depends(get_db)):
    data = build_summary(db, user, start, end)
    goal = profiles.latest_goal(db, user)
    content = build_pdf(user.email, goal, data)
    filename = f"report_{start}_{end}.pdf"
    return Response(content, media_type="application/pdf",
                    headers={"Content-Disposition": f'attachment; filename="{filename}"'})
