"""建表验收：直接问 SQLite 现在有什么，全程不经过 SQLAlchemy。

用法：
    .venv/Scripts/python.exe _verify_users.py
"""

import sqlite3
from pathlib import Path

DB = Path(__file__).resolve().parent.parent / "puzzle.db"
conn = sqlite3.connect(DB)
conn.row_factory = sqlite3.Row

TABLES = [r[0] for r in conn.execute(
    "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")]

print("=== 表清单 ===")
print(TABLES)

if "users" not in TABLES:
    print("\n[!] users 表不存在 —— 建表命令还没跑成功。先执行：")
    print('    .venv/Scripts/python.exe -c "from db import Base, engine; import db_models; Base.metadata.create_all(engine)"')
    raise SystemExit(1)

print("\n=== PRAGMA table_info(users) ===")
print(f"{'cid':>3}  {'name':<16} {'type':<14} {'notnull':>7} {'default':>8} {'pk':>2}")
for r in conn.execute("PRAGMA table_info(users)"):
    default = "NULL" if r["dflt_value"] is None else r["dflt_value"]
    print(f"{r['cid']:>3}  {r['name']:<16} {r['type']:<14} "
          f"{r['notnull']:>7} {default:>8} {r['pk']:>2}")

print("\n=== PRAGMA index_list(users) ===")
print(f"{'seq':>3}  {'name':<26} {'unique':>6} {'origin':>6} {'partial':>7}")
indexes = list(conn.execute("PRAGMA index_list(users)"))
if not indexes:
    print("  （没有任何索引）")
for r in indexes:
    print(f"{r['seq']:>3}  {r['name']:<26} {r['unique']:>6} "
          f"{r['origin']:>6} {r['partial']:>7}")

print("\n=== 每个索引覆盖的列 ===")
for r in indexes:
    iname = r["name"]
    cols = [c["name"] for c in conn.execute("PRAGMA index_info(%s)" % iname)]
    print(f"  {iname}: {cols}")

print("\n=== SQLite 保存的建表原文 ===")
row = conn.execute("SELECT sql FROM sqlite_master WHERE name='users'").fetchone()
print(row["sql"] if row else "（无）")

print("\n=== 行数 ===")
print("users 行数:", conn.execute("SELECT count(*) FROM users").fetchone()[0])

conn.close()
