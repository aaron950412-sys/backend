from contextlib import asynccontextmanager

from fastapi import FastAPI

import auth
import foods
import profiles
import records
import reports
import weights
from database import Base, engine


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(engine)  # 只建立還不存在的表，不會動到現有資料
    yield


app = FastAPI(lifespan=lifespan)
app.include_router(auth.router)
app.include_router(profiles.router)
app.include_router(foods.router)
app.include_router(records.router)
app.include_router(weights.router)
app.include_router(reports.router)


@app.get("/api/hello")
def hello():
    return {"message": "後端連上了"}
