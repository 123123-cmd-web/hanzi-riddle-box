"""Day 4 · B 部分：favorites 表重建迁移。

把唯一约束从「puzzle_id 单列」改成「(user_id, puzzle_id) 复合」。

   改之前：全世界只能收藏同一条谜题一次
   改之后：每个用户各收藏一次

SQLite 不能给已有表加 UNIQUE 约束，所以只能重建：
   ① 建新表 → ② 搬数据 → ③ 删旧表 → ④ 改名

跑法：
   .venv/Scripts/python.exe migrate_day4.py

这个脚本可以重复跑：已经迁移过就直接退出，不会动数据。
"""

import shutil
import sqlite3
import sys
from datetime import datetime
from pathlib import Path

# 默认迁移项目里的 puzzle.db；也可以传一个路径，用于先在副本上演练
DB_PATH = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else Path(__file__).resolve().parent / "puzzle.db"
BACKUP_PATH = DB_PATH.with_name(f"{DB_PATH.name}.bak-{datetime.now():%Y%m%d-%H%M%S}")

# 旧收藏没有归属人，统一挂到 1 号用户（alice）名下
OWNER_ID = 1

NEW_TABLE_SQL = """
CREATE TABLE favorites_new (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    puzzle_id INTEGER NOT NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    FOREIGN KEY (user_id) REFERENCES users (id),
    FOREIGN KEY (puzzle_id) REFERENCES puzzles (id),
    CONSTRAINT uq_favorite_user_puzzle UNIQUE (user_id, puzzle_id)
)
"""


def column_names(conn: sqlite3.Connection, table: str) -> list[str]:
    return [row[1] for row in conn.execute(f"PRAGMA table_info({table})")]


def show_indexes(conn: sqlite3.Connection, table: str) -> None:
    for row in conn.execute(f"PRAGMA index_list({table})"):
        _, name, unique, origin, _ = row
        cols = [c[2] for c in conn.execute(f"PRAGMA index_info('{name}')")]
        print(f"      索引 {name}  唯一={unique}  来源={origin}  覆盖列={cols}")


def main() -> None:
    if not DB_PATH.exists():
        raise SystemExit(f"找不到数据库：{DB_PATH}")

    conn = sqlite3.connect(DB_PATH)
    conn.isolation_level = None  # 关掉自动提交，事务由我们手动 BEGIN / COMMIT

    # ---------- 前置检查 ----------
    if "user_id" in column_names(conn, "favorites"):
        print("favorites 已经有 user_id 列，说明迁移过了，什么都不做。")
        show_indexes(conn, "favorites")
        conn.close()
        return

    owner = conn.execute("SELECT id, username FROM users WHERE id = ?", (OWNER_ID,)).fetchone()
    if owner is None:
        conn.close()
        raise SystemExit(f"users 表里没有 id={OWNER_ID} 的用户。先注册一个（_test_register.py）再迁移。")

    before_count = conn.execute("SELECT COUNT(*) FROM favorites").fetchone()[0]
    before_rows = conn.execute(
        "SELECT id, puzzle_id, created_at FROM favorites ORDER BY id"
    ).fetchall()

    # ---------- 备份 ----------
    shutil.copy2(DB_PATH, BACKUP_PATH)
    print(f"[0] 已备份整库 -> {BACKUP_PATH.name}（{BACKUP_PATH.stat().st_size} 字节）")

    print(f"\n[?] 旧表 {before_count} 条数据，将归属给 {owner[1]}（id={owner[0]}）")
    for r in before_rows:
        print(f"      id={r[0]}  puzzle_id={r[1]}  {r[2]}")

    # PRAGMA foreign_keys 必须在事务外设置，事务内设置是无效的（SQLite 官方明确说明）
    conn.execute("PRAGMA foreign_keys = OFF")

    try:
        conn.execute("BEGIN")

        print("\n[1] 建新表 favorites_new")
        conn.execute(NEW_TABLE_SQL)

        print("[2] 搬数据（user_id 写死为 1，因为旧数据没有归属人）")
        conn.execute(
            """INSERT INTO favorites_new (id, user_id, puzzle_id, created_at, updated_at)
               SELECT id, ?, puzzle_id, created_at, updated_at FROM favorites""",
            (OWNER_ID,),
        )
        moved = conn.execute("SELECT COUNT(*) FROM favorites_new").fetchone()[0]
        if moved != before_count:
            raise RuntimeError(f"搬过来的行数不对：期望 {before_count}，实际 {moved}")
        print(f"      搬了 {moved} 条，行数核对一致")

        print("[3] 删掉旧表 favorites")
        conn.execute("DROP TABLE favorites")

        print("[4] 把 favorites_new 改名成 favorites")
        conn.execute("ALTER TABLE favorites_new RENAME TO favorites")

        conn.execute("COMMIT")
        print("\n[OK] 迁移成功，已提交")

    except Exception as exc:
        conn.execute("ROLLBACK")
        conn.close()
        print(f"\n[FAIL] {type(exc).__name__}: {exc}")
        print(f"       已回滚，数据库保持原样。备份仍在 {BACKUP_PATH.name}")
        raise SystemExit(1)

    conn.execute("PRAGMA foreign_keys = ON")

    # ---------- 迁移后核对 ----------
    print("\n=== 迁移后的 favorites ===")
    print(f"{'序号':<5}{'列名':<14}{'类型':<12}{'非空':<6}{'主键'}")
    for cid, name, typ, notnull, _dflt, pk in conn.execute("PRAGMA table_info(favorites)"):
        print(f"{cid:<5}{name:<14}{typ:<12}{notnull:<6}{pk}")

    print("\n=== 索引 ===")
    show_indexes(conn, "favorites")

    print("\n=== 数据 ===")
    for row in conn.execute(
        "SELECT f.id, u.username, f.puzzle_id, f.created_at "
        "FROM favorites f JOIN users u ON u.id = f.user_id ORDER BY f.id"
    ):
        print(f"      id={row[0]}  {row[1]} 收藏了 谜题{row[2]}  ({row[3]})")

    conn.close()
    print(f"\n备份文件保留在：{BACKUP_PATH}")
    print("确认无误后可以删掉它。")


if __name__ == "__main__":
    main()
