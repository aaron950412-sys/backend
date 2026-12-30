"""註冊、登入、登出。"""
import hashlib
import secrets
from datetime import datetime, timedelta, timezone

import bcrypt
from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from database import get_db
from models import LoginSession, User

SESSION_DAYS = 7
MAX_FAILURES = 5
LOCK_TIME = timedelta(minutes=15)
# 每個 Email 最近登入失敗的時間 (存在記憶體，伺服器重開就清掉)
failures: dict[str, list[datetime]] = {}

router = APIRouter(prefix="/api/auth", tags=["帳號"])
bearer = HTTPBearer(auto_error=False)


class Credentials(BaseModel):
    email: str = Field(max_length=255)
    password: str

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        return value.strip().lower()


class RegisterData(Credentials):
    email: str = Field(max_length=255, pattern=r"^\s*[^@\s]+@[^@\s]+\.[^@\s]+\s*$")
    password: str = Field(min_length=8)

    @field_validator("password")
    @classmethod
    def check_length(cls, value: str) -> str:
        if len(value.encode()) > 72:  # bcrypt 的上限
            raise ValueError("密碼太長")
        return value


def now() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def start_session(db: Session, user: User) -> dict:
    token = secrets.token_urlsafe(32)
    db.execute(delete(LoginSession).where(LoginSession.expires_at < now()))
    db.add(LoginSession(
        token_hash=hash_token(token),
        user_id=user.user_id,
        expires_at=now() + timedelta(days=SESSION_DAYS),
    ))
    db.commit()
    return {"token": token, "email": user.email}


def current_user(
    cred: HTTPAuthorizationCredentials | None = Depends(bearer),
    db: Session = Depends(get_db),
) -> User:
    """需要登入的 API 都用這個取得目前使用者。"""
    if cred:
        session = db.get(LoginSession, hash_token(cred.credentials))
        if session and session.expires_at > now():
            return db.get(User, session.user_id)
    raise HTTPException(401, "請先登入")


@router.post("/register", status_code=201)
def register(data: RegisterData, db: Session = Depends(get_db)):
    user = User(
        email=data.email,
        password_hash=bcrypt.hashpw(data.password.encode(), bcrypt.gensalt()).decode(),
    )
    db.add(user)
    try:
        db.commit()
    except IntegrityError:
        raise HTTPException(409, "這個 Email 已經註冊過了")
    return start_session(db, user)


@router.post("/login")
def login(data: Credentials, db: Session = Depends(get_db)):
    recent = [t for t in failures.get(data.email, []) if t > now() - LOCK_TIME]
    if len(recent) >= MAX_FAILURES:
        raise HTTPException(429, "密碼錯誤太多次，請 15 分鐘後再試")
    user = db.scalar(select(User).where(User.email == data.email))
    password = data.password.encode()
    if not user or len(password) > 72 or not bcrypt.checkpw(password, user.password_hash.encode()):
        failures[data.email] = recent + [now()]
        raise HTTPException(401, "Email 或密碼錯誤")
    failures.pop(data.email, None)
    return start_session(db, user)


@router.get("/me")
def me(user: User = Depends(current_user)):
    return {"email": user.email}


@router.post("/logout", status_code=204)
def logout(
    cred: HTTPAuthorizationCredentials | None = Depends(bearer),
    db: Session = Depends(get_db),
):
    if cred:
        db.execute(delete(LoginSession).where(LoginSession.token_hash == hash_token(cred.credentials)))
        db.commit()
