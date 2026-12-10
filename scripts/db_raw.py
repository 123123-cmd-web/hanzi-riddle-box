"""Day 3 模块 A 第一步：用 sqlite3 建库建表。

用法：python db_raw.py
跑完会多出 puzzle.db 文件 —— 整个数据库就是一个文件。
"""
import sqlite3

# 连接，文件不存在在会自动创建
conn = sqlite3.connect("puzzle.db")

# 游标，用来执行SQL
cursor = conn.cursor()

cursor.execute("""
  CREATE TABLE IF NOT EXISTS puzzles (
       id INTEGER PRIMARY KEY AUTOINCREMENT,
       word TEXT NOT NULL,
       difficulty TEXT NULL DEFAULT 'easy',
       hint_count INTEGER NULL DEFAULT 1,
       answer TEXT,
       hint   TEXT,
       created_at TEXT NOT NULL,
       updated_at TEXT NOT NULL
  )
""")
cursor.execute("""
 CREATE TABLE IF NOT EXISTS favorites (
       id INTEGER PRIMARY KEY AUTOINCREMENT,
       puzzle_id INTEGER NOT NULL UNIQUE,
       created_at TEXT NOT NULL,
       updated_at TEXT NOT NULL,
       FOREIGN KEY (puzzle_id) REFERENCES puzzles (id)
       )
      """ )

conn.commit()
conn.close()
print("建表完成,数据库文件：puzzle.db")