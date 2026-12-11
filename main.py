"""汉字谜盒 · FastAPI 项目入口。

只负责三件事：建 app、挂路由、启动。
所有具体接口都在 routers/ 目录下：
    routers/ai.py        /ai/*
    routers/auth.py      /auth/*
    routers/favorites.py /favorites/*
    routers/play.py      /play/*   （玩家视角：出题 + 判题）
    routers/puzzles.py   /puzzles/* （管理视角：能看到谜底）

前端页面在 static/index.html，由根路径 / 直接返回。

启动：uvicorn main:app --reload
"""

from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from errors import UTF8JSONResponse, register_error_handlers, register_middleware

import db_models  # noqa: F401  必须留着，否则 Base 不知道有哪些表
from db import Base, SessionLocal, engine
from db_models import Puzzle
from routers import ai, auth, favorites, play, puzzles

# 静态文件目录（前端页面放在这里）
STATIC_DIR = Path(__file__).parent / "static"


def init_db() -> None:
    """建表；如果库是空的，塞三条带谜面的初始谜题。

    谜面必须给，否则 /play/puzzle 出不了题（它只挑谜面非空的题）。
    """
    Base.metadata.create_all(engine)
    db = SessionLocal()
    try:
        if db.query(Puzzle).count() == 0:
            now = datetime.now(timezone.utc).isoformat(timespec="seconds")
            seeds = [
                ("雨", "hard", "千条线，万条线，落在水里看不见", "从云里落下来的"),
                ("梦", "easy", "夜深人静才来，天亮无影无踪", "闭上眼以后的事"),
                ("灯", "normal", "一点火光罩层纱，黑屋子靠它照亮", "照亮用的"),
            ]
            for word, diff, riddle, hint in seeds:
                db.add(Puzzle(
                    word=word, difficulty=diff, hint_count=1,
                    answer=riddle, hint=hint,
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
    version="0.5.0",
    lifespan=lifespan,
    # 显式带 charset=utf-8，否则部分手机浏览器会把中文按 GBK 解码成乱码
    default_response_class=UTF8JSONResponse,
)
register_error_handlers(app)
register_middleware(app)
app.include_router(ai.router)
app.include_router(auth.router)
app.include_router(favorites.router)
app.include_router(play.router)
app.include_router(puzzles.router)

# 把 static/ 目录挂到 /static 下（现在页面是单文件，用不到额外资源，留着以后加 CSS/图片）
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


@app.get("/", include_in_schema=False)
def index() -> FileResponse:
    """根路径直接返回游戏页面，不再是那段 JSON 门牌。"""
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/info", tags=["元信息"])
def read_root():
    """原来的 JSON 门牌，挪到 /info。脚本用它判断服务是否活着。"""
    return {
        "name": "汉字谜盒 API",
        "version": "0.5.0",
        "docs": "/docs",
        "endpoints": {
            "puzzles": "/puzzles",
            "play": "/play/puzzle",
            "auth": "/auth/register",
            "ai": "/ai/puzzle",
        },
    }

