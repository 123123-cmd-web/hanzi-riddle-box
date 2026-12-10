"""谜题相关路由：列表、计数、查单条、新建。"""

from datetime import datetime, timezone
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from db import get_db
from db_models import Puzzle
from schemas import PuzzleRequest, PuzzleResponse

router = APIRouter(prefix="/puzzles", tags=["谜题"])


def get_puzzle_or_404(puzzle_id: int, db: Session = Depends(get_db)) -> Puzzle:
    """按主键取一条谜题，取不到就 404。作为依赖被各个路由复用。"""
    puzzle = db.get(Puzzle, puzzle_id)
    if puzzle is None:
        raise HTTPException(status_code=404, detail=f"谜题{puzzle_id}不存在")
    return puzzle


@router.get("", response_model=list[PuzzleResponse])
def list_puzzles(
    limit: Annotated[int, Query(ge=1, le=100)] = 10,
    difficulty: str | None = None,
    db: Session = Depends(get_db),
):
    stmt = select(Puzzle)
    if difficulty:
        stmt = stmt.where(Puzzle.difficulty == difficulty)
    stmt = stmt.limit(limit)

    return list(db.scalars(stmt).all())


# 注意：/count 必须写在 /{puzzle_id} 之前，否则 count 会被当成 puzzle_id
@router.get("/count")
def count_puzzles(db: Session = Depends(get_db)):
    total = db.scalar(select(func.count()).select_from(Puzzle))
    return {"total": total}


@router.get("/{puzzle_id}", response_model=PuzzleResponse)
def get_puzzle(puzzle: Puzzle = Depends(get_puzzle_or_404)):
    return puzzle


@router.post("", response_model=PuzzleResponse, status_code=201)
def create_puzzle(req: PuzzleRequest, db: Session = Depends(get_db)):
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    puzzle = Puzzle(
        word=req.word,
        difficulty=req.difficulty,
        hint_count=req.hint_count,
        answer=req.answer,
        hint=req.hint,
        created_at=now,
        updated_at=now,
    )
    db.add(puzzle)
    db.commit()
    db.refresh(puzzle)

    return puzzle
