"""汉字谜盒 · FastAPI 项目入口。

只负责三件事：建 app、挂路由、启动。
所有具体接口都在 routers/ 目录下：
    routers/ai.py        /ai/*
    routers/auth.py      /auth/*
    routers/favorites.py /favorites/*
    routers/puzzles.py   /puzzles/*

启动：uvicorn main:app --reload
"""

from fastapi import FastAPI
from errors import register_error_handlers, register_middleware

from routers import ai, auth, favorites, puzzles

app = FastAPI(title="汉字谜盒", version="0.4.0")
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

