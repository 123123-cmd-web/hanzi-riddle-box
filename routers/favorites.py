"""收藏相关路由。

收藏是「我的」东西，所以每个接口都先过一道 get_current_user。
没带 token 或 token 无效，请求在进入函数体之前就 401 了。
"""

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from db import get_db
from db_models import Favorite, Puzzle, User
from routers.auth import get_current_user
from schemas import FavoriteRequest, FavoriteResponse

router = APIRouter(prefix="/favorites", tags=["收藏"])


def ensure_puzzle_exists(puzzle_id: int, db: Session) -> None:
    if db.get(Puzzle, puzzle_id) is None:
        raise HTTPException(status_code=404, detail=f"谜题{puzzle_id}不存在")


def get_my_favorite_or_404(
    fav_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Favorite:
    """只查「我自己的」收藏。别人的收藏一律当作不存在，返回 404。"""
    fav = db.scalar(
        select(Favorite).where(
            Favorite.id == fav_id,
            Favorite.user_id == current_user.id,
        )
    )
    if fav is None:
        raise HTTPException(status_code=404, detail=f"收藏{fav_id}不存在")
    return fav


@router.post("", response_model=FavoriteResponse, status_code=201)
def create_favorite(
    req: FavoriteRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ensure_puzzle_exists(req.puzzle_id, db)

    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    fav = Favorite(
        user_id=current_user.id,          # 主人就是门卫认出来的那个人
        puzzle_id=req.puzzle_id,
        created_at=now,
        updated_at=now,
    )

    try:
        db.add(fav)
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail=f"谜题{req.puzzle_id}已经收藏过了")

    db.refresh(fav)
    return fav


@router.get("", response_model=list[FavoriteResponse])
def list_favorites(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    stmt = (
        select(Favorite)
        .where(Favorite.user_id == current_user.id)   # 只看自己的
        .order_by(Favorite.id.desc())
    )
    return list(db.scalars(stmt).all())


@router.delete("/{fav_id}", status_code=204)
def delete_favorite(
    fav: Favorite = Depends(get_my_favorite_or_404),
    db: Session = Depends(get_db),
):
    db.delete(fav)
    db.commit()
