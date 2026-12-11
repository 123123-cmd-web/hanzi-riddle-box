"""玩家视角的接口：出题 + 判题。

和 /puzzles 的区别很重要：
    /puzzles  管理视角——能看到全部字段，包括谜底 word（建题、改题用）
    /play     玩家视角——只看得到谜面 riddle，拿不到谜底 word（玩游戏用）

这两个视角必须分开，否则玩家一调 /puzzles 就把答案全看光了。

字段说明（数据库里命名反直觉，这里统一对齐语义）：
    Puzzle.answer  = 谜面（给玩家看的题目）
    Puzzle.word    = 谜底（玩家要猜的那个字）
"""

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from db import get_db
from db_models import Puzzle
from schemas import GuessRequest, GuessResponse, PlayPuzzleResponse

router = APIRouter(prefix="/play", tags=["游戏"])


def to_play_response(puzzle: Puzzle) -> PlayPuzzleResponse:
    """把数据库对象"翻译"成玩家能看的形状：answer → riddle，并带上谜底字数。"""
    return PlayPuzzleResponse(
        id=puzzle.id,
        riddle=puzzle.answer,
        hint=puzzle.hint,
        difficulty=puzzle.difficulty,
        length=len(puzzle.word),
    )


def get_playable_or_404(puzzle_id: int, db: Session) -> Puzzle:
    """取一条"有谜面"的题。没谜面的题不能出给玩家，否则页面是空的。"""
    puzzle = db.get(Puzzle, puzzle_id)
    if puzzle is None:
        raise HTTPException(status_code=404, detail=f"谜题{puzzle_id}不存在")
    if not (puzzle.answer or "").strip():
        raise HTTPException(status_code=404, detail=f"谜题{puzzle_id}还没有谜面，换一题吧")
    return puzzle


@router.get("/puzzle", response_model=PlayPuzzleResponse)
def random_puzzle(
    difficulty: str | None = Query(default=None, description="按难度过滤：easy / normal / hard"),
    db: Session = Depends(get_db),
):
    """随机出一道题。

    两个细节：
    1. 只挑谜面非空且非空字符串的题——种数据那 5 条只有提示没有谜面。
    2. 随机用 SQL 的 ORDER BY random() LIMIT 1，不用把全表读进内存再抽。
    """
    stmt = select(Puzzle).where(Puzzle.answer.isnot(None), Puzzle.answer != "")
    if difficulty:
        stmt = stmt.where(Puzzle.difficulty == difficulty)

    puzzle = db.scalar(stmt.order_by(func.random()).limit(1))
    if puzzle is None:
        raise HTTPException(status_code=404, detail="这个难度下还没有可玩的谜题")

    return to_play_response(puzzle)


# 注意：这条要写在 /puzzle 后面。路径段数不同，其实不冲突，但顺序清楚更好读。
@router.get("/puzzle/{puzzle_id}", response_model=PlayPuzzleResponse)
def get_puzzle(puzzle_id: int, db: Session = Depends(get_db)):
    """按编号取一道题。前端 AI 出题后拿 id 来取谜面，走这里。"""
    return to_play_response(get_playable_or_404(puzzle_id, db))


@router.post("/guess", response_model=GuessResponse)
def guess(req: GuessRequest, db: Session = Depends(get_db)):
    """判对错。猜对返回谜底，猜错只返回提示。"""
    puzzle = db.get(Puzzle, req.puzzle_id)
    if puzzle is None:
        raise HTTPException(status_code=404, detail=f"谜题{req.puzzle_id}不存在")

    # strip 一下：玩家手打容易带前后空格，没必要因为这个判错
    if req.guess.strip() == puzzle.word:
        return GuessResponse(
            correct=True,
            message=f"猜对了！就是「{puzzle.word}」",
            answer=puzzle.word,
        )

    return GuessResponse(
        correct=False,
        message="不对，再想想",
        hint=puzzle.hint,
    )
