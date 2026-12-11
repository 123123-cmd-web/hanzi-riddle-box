"""补数据：给"有提示但没谜面"的谜题填上谜面。

背景：最早种数据时只写了 hint（提示），answer（谜面）留了空字符串。
结果 /play/puzzle 一道题都出不来——它只挑谜面非空的题。

这个脚本按谜底 word 匹配预设谜面，把历史数据补全。

跑法（项目根目录）：
    python -m scripts._fix_riddles

幂等：已经有谜面的题一个字都不动，重复跑安全。
"""

import sys
from datetime import datetime, timezone

from db import SessionLocal
from db_models import Puzzle

# 按谜底配的谜面。都写成拆字谜的风格，跟已有的 hint 不重复。
RIDDLE_BY_WORD = {
    "明": "太阳月亮并肩站，一照天下都亮堂",
    "林": "两棵树儿并排长，走进里面不见天",
    "休": "一人靠着大树站，歇歇脚来喘口气",
    "思": "心上一块方田地，翻来覆去睡不着",
    "晶": "三个太阳天上挂，闪闪发亮照四方",
}


def main() -> None:
    db = SessionLocal()
    fixed: list[tuple[int, str]] = []
    missing: list[tuple[int, str]] = []

    try:
        for puzzle in db.query(Puzzle).order_by(Puzzle.id).all():
            if (puzzle.answer or "").strip():
                continue  # 已经有谜面，不动

            riddle = RIDDLE_BY_WORD.get(puzzle.word)
            if riddle is None:
                missing.append((puzzle.id, puzzle.word))
                continue

            puzzle.answer = riddle
            puzzle.updated_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
            fixed.append((puzzle.id, puzzle.word))

        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()

    print("=" * 52)
    if fixed:
        print(f"已补谜面 {len(fixed)} 条：")
        for pid, word in fixed:
            print(f"  id={pid}  谜底「{word}」→ {RIDDLE_BY_WORD[word]}")
    else:
        print("没有需要补的题（都已经有谜面了）")

    if missing:
        print(f"\n另有 {len(missing)} 条没有预设谜面，需手动建：")
        for pid, word in missing:
            print(f"  id={pid}  谜底「{word}」")

    # 复查：还有几条谜面是空的
    db = SessionLocal()
    try:
        total = db.query(Puzzle).count()
        empty = (
            db.query(Puzzle)
            .filter((Puzzle.answer.is_(None)) | (Puzzle.answer == ""))
            .count()
        )
    finally:
        db.close()

    print("-" * 52)
    print(f"共 {total} 条谜题，其中 {total - empty} 条可玩，{empty} 条缺谜面")
    print("=" * 52)

    # 只要还有缺谜面的，就说明 /play 会少题，退出码给 1 提醒
    sys.exit(1 if empty else 0)


if __name__ == "__main__":
    main()
