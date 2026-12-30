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
