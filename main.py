"""汉字谜盒 · FastAPI 项目入口。

只负责三件事：建 app、挂路由、启动。
所有具体接口都在 routers/ 目录下：
    routers/ai.py        /ai/*
    routers/auth.py      /auth/*
    routers/favorites.py /favorites/*
    routers/puzzles.py   /puzzles/*

启动：uvicorn main:app --reload
"""

from contextlib import asynccontextmanager
from datetime import datetime, timezone

from fastapi import FastAPI
from errors import UTF8JSONResponse, register_error_handlers, register_middleware

import db_models  # noqa: F401  必须留着，否则 Base 不知道有哪些表
from db import Base, SessionLocal, engine
from db_models import Puzzle
from routers import ai, auth, favorites, puzzles


def init_db() -> None:
    """建表；如果库是空的，塞三条初始谜题。"""
    Base.metadata.create_all(engine)
    db = SessionLocal()
    try:
        if db.query(Puzzle).count() == 0:
            now = datetime.now(timezone.utc).isoformat(timespec="seconds")
            for word, diff in [("雨", "hard"), ("梦", "easy"), ("灯", "normal")]:
                db.add(Puzzle(
                    word=word, difficulty=diff, hint_count=1,
                    answer=None, hint=None,
                    created_at=now, updated_at=now,
                ))
            db.commit()
    finally:
        db.close()


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    yield


app = FastAPI(
    title="汉字谜盒",
    version="0.4.0",
    lifespan=lifespan,
    # 显式带 charset=utf-8，否则部分手机浏览器会把中文按 GBK 解码成乱码
    default_response_class=UTF8JSONResponse,
)
register_error_handlers(app)
register_middleware(app)
app.include_router(ai.router)
app.include_router(auth.router)
app.include_router(favorites.router)
app.include_router(puzzles.router)


@app.get("/")
def read_root():
    return {
        "name": "汉字谜盒 API",
        "version": "0.4.0",
        "docs": "/docs",
        "endpoints": {"puzzles": "/puzzles", "auth": "/auth/register", "ai": "/ai/hint"},
    }

