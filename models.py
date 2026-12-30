"""資料表定義。"""
from datetime import date, datetime

from sqlalchemy import ForeignKey, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from database import Base


class User(Base):
    __tablename__ = "users"

    user_id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(255), unique=True)
    password_hash: Mapped[str] = mapped_column(String(100))
    # 下面兩欄在「個人資料」步驟填入
    birth_date: Mapped[date | None]
    gender: Mapped[str | None] = mapped_column(String(10))


class LoginSession(Base):
    __tablename__ = "sessions"

    # 只存登入憑證的雜湊值，資料庫外洩也無法直接拿來登入
    token_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.user_id", ondelete="CASCADE"))
    expires_at: Mapped[datetime]  # UTC


class Goal(Base):
    __tablename__ = "goals"
    __table_args__ = (UniqueConstraint("user_id", "start_date"),)

    goal_id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.user_id", ondelete="CASCADE"))
    height: Mapped[float]
    weight: Mapped[float]
    target_weight: Mapped[float | None]
    activity_level: Mapped[str] = mapped_column(String(20))
    goal_type: Mapped[str] = mapped_column(String(10))
    suggested_kcal: Mapped[int]
    start_date: Mapped[date]


class Food(Base):
    __tablename__ = "foods"

    food_id: Mapped[int] = mapped_column(primary_key=True)
    # 空白代表系統食物 (大家都看得到)；有值代表某位使用者的自訂食物
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.user_id", ondelete="CASCADE"))
    food_name: Mapped[str] = mapped_column(String(100))
    category: Mapped[str] = mapped_column(String(10), default="其他", server_default="其他")
    serving_unit: Mapped[str] = mapped_column(String(50))
    # 以下都是「每一份」的數值
    kcal_per_unit: Mapped[float]
    protein: Mapped[float]
    fat: Mapped[float]
    carbs: Mapped[float]
    source: Mapped[str] = mapped_column(String(200))
    checked_date: Mapped[date | None]


class DietRecord(Base):
    __tablename__ = "diet_records"
    __table_args__ = (UniqueConstraint("user_id", "record_date", "meal_type"),)

    record_id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.user_id", ondelete="CASCADE"))
    record_date: Mapped[date]
    meal_type: Mapped[str] = mapped_column(String(10))


class RecordItem(Base):
    __tablename__ = "record_items"

    item_id: Mapped[int] = mapped_column(primary_key=True)
    record_id: Mapped[int] = mapped_column(ForeignKey("diet_records.record_id", ondelete="CASCADE"))
    food_id: Mapped[int] = mapped_column(ForeignKey("foods.food_id"))
    servings: Mapped[float]
    # 記錄當下的數值，之後食物資料修正也不會改到歷史紀錄
    kcal: Mapped[float]
    protein: Mapped[float]
    fat: Mapped[float]
    carbs: Mapped[float]


class WeightLog(Base):
    __tablename__ = "weight_logs"
    __table_args__ = (UniqueConstraint("user_id", "log_date"),)

    weight_id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.user_id", ondelete="CASCADE"))
    log_date: Mapped[date]
    weight: Mapped[float]
