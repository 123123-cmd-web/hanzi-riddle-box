"""数据库连接配置。整个项目只有这一个地方管"怎么连数据库"。"""

from pathlib import Path

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker

# 用绝对路径，不管从哪个目录启动都能找到 puzzle.db
DB_PATH = Path(__file__).resolve().parent / "puzzle.db"

engine = create_engine(
    f"sqlite:///{DB_PATH.as_posix()}",
    connect_args={"check_same_thread": False},
)

SessionLocal = sessionmaker(bind=engine)


class Base(DeclarativeBase):
    """所有 ORM 模型的基类。继承它的类，才会被识别成一张表。"""

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()