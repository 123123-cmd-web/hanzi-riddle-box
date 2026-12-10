"""ORM 模型：每个类对应数据库里的一张表。"""

from sqlalchemy import ForeignKey, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from db import Base


class Puzzle(Base):
    __tablename__ = "puzzles"

    id: Mapped[int] = mapped_column(primary_key=True)
    word: Mapped[str] = mapped_column(String(10))
    difficulty: Mapped[str] = mapped_column(String(10), default="easy")
    hint_count: Mapped[int] = mapped_column(default=1)
    answer: Mapped[str | None]
    hint: Mapped[str | None]
    created_at: Mapped[str]
    updated_at: Mapped[str]


class Favorite(Base):
    __tablename__ = "favorites"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    puzzle_id: Mapped[int] = mapped_column(ForeignKey("puzzles.id"))
    created_at: Mapped[str]
    updated_at: Mapped[str]

    __table_args__ = (UniqueConstraint("user_id", "puzzle_id"),)


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    username: Mapped[str] = mapped_column(String(20), unique=True, index=True)
    hashed_password: Mapped[str] = mapped_column(String(128))
    created_at: Mapped[str]
    updated_at: Mapped[str]
