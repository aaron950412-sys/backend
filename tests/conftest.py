"""測試共用設定：使用記憶體中的 SQLite，不會碰到學校資料庫。"""
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from auth import failures
from database import Base, get_db
from main import app


@pytest.fixture
def db_factory():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    factory = sessionmaker(engine)

    def override():
        with factory() as db:
            yield db

    app.dependency_overrides[get_db] = override
    failures.clear()
    yield factory
    app.dependency_overrides.clear()


@pytest.fixture
def client(db_factory):
    return TestClient(app)  # 不用 with，所以不會執行建表 (lifespan)
