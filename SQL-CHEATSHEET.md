# SQLite + Python 速查卡

> 配套 `DAY3.md` 使用。写接口时对照查，不用记原理。
> 项目数据库：`puzzle.db`，两张表 `puzzles` / `favorites`。

---

## 1. 四步开场（每个接口都长这样）

```python
conn = sqlite3.connect("puzzle.db")   # ① 连
conn.row_factory = sqlite3.Row        # ② 让行能按列名取值
cursor = conn.cursor()                # ③ 拿游标
# ... 干活 ...
conn.close()                          # ④ 关
```

**顺序不能乱**：`row_factory` 必须在 `connect` 之后、`fetchone()` 之前设置。

---

## 2. 取值方式

| 写法 | 拿到什么 |
| --- | --- |
| `cursor.fetchone()` | 一条，`sqlite3.Row` 或 `None` |
| `cursor.fetchall()` | 全部，`list[Row]`，可能为空 `[]` |
| `row["word"]` | 按列名取（需设了 `row_factory`） |
| `dict(row)` | 转成普通字典，交给前端用 |
| `cursor.lastrowid` | 刚 INSERT 那条的 id |
| `cursor.rowcount` | 影响了几行 |

---

## 3. 插入（POST 接口）

```python
now = datetime.now(timezone.utc).isoformat(timespec="seconds")

cursor.execute(
    """INSERT INTO puzzles
       (word, difficulty, hint_count, answer, hint, created_at, updated_at)
       VALUES (?, ?, ?, ?, ?, ?, ?)""",
    (req.word, req.difficulty, req.hint_count, req.answer, req.hint, now, now),
)
new_id = cursor.lastrowid     # ← 必须在 commit 前、下一条 SQL 前抢
conn.commit()
```

- `id` 不用传，`AUTOINCREMENT` 自动给
- **`?` 的个数必须和字段个数一致**
- 值里可以是 `None`，存进去就是 `NULL`

---

## 4. 查一条（GET /xxx/{id}）

```python
cursor.execute("SELECT * FROM puzzles WHERE id = ?", (puzzle_id,))
row = cursor.fetchone()

if row is None:
    raise HTTPException(status_code=404, detail=f"谜题 {puzzle_id} 不存在")

return dict(row)
```

⚠️ `fetchone()` 查不到返回 **`None`**，不是报错。不判断就 `row["x"]` 会炸。

---

## 5. 查列表（GET /xxx）

```python
cursor.execute(
    "SELECT * FROM puzzles ORDER BY id DESC LIMIT ? OFFSET ?",
    (limit, offset),
)
rows = cursor.fetchall()
return [dict(r) for r in rows]
```

带条件：

```python
cursor.execute(
    "SELECT * FROM puzzles WHERE difficulty = ? LIMIT ?",
    (difficulty, limit),
)
```

---

## 6. 计数（GET /xxx/count）

```python
cursor.execute("SELECT COUNT(*) FROM puzzles")
total = cursor.fetchone()[0]      # 注意 [0]，结果是一行一列的元组
return {"total": total}
```

---

## 7. 删除（DELETE）

```python
cursor.execute("DELETE FROM favorites WHERE id = ?", (fav_id,))
conn.commit()
```

---

## 8. 修改（UPDATE）

```python
cursor.execute(
    "UPDATE puzzles SET hint = ?, updated_at = ? WHERE id = ?",
    (new_hint, now, puzzle_id),
)
conn.commit()
```

⚠️ **`DELETE` / `UPDATE` 不写 `WHERE` = 全表遭殃**，而且没有撤销。

---

## 9. 什么时候要 `commit()`

| 语句 | commit？ |
| --- | --- |
| `INSERT` | ✅ 必须 |
| `UPDATE` | ✅ 必须 |
| `DELETE` | ✅ 必须 |
| `SELECT` | ❌ 不需要 |

**忘了 commit，程序不报错，但数据不见了。** 这是头号坑。

---

## 10. 报错对照表

| 报错 | 原因 | 怎么修 |
| --- | --- | --- |
| `near "xxx": syntax error` | 上一行末尾缺逗号，或括号不成对 | 往上看一行 |
| `no such table: xxx` | 表名拼错，或 `puzzle.db` 不在当前目录 | 检查文件名/工作目录 |
| `Incorrect number of bindings` | `?` 的个数和元组里值的个数不一致 | 数一遍 |
| `NOT NULL constraint failed` | 必填字段没给值（比如 `updated_at`） | 补上 |
| `UNIQUE constraint failed` | 插了重复值（`favorites.puzzle_id` 已有） | 转成 409 |
| `database is locked` | 连接没 `close()` | 每个接口都要关 |
| `tuple indices must be integers` | 忘了 `row_factory`，或在用元组 | 加 `row_factory` |
| `NoneType is not subscriptable` | `fetchone()` 返回 `None` 还去取字段 | 先判断 `is None` |

---

## 11. 三条铁律

1. **永远用 `?` 传参，永远不用 f-string 拼 SQL** —— 防 SQL 注入
2. **写完一定要 `conn.close()`** —— 不关会锁库
3. **`lastrowid` 紧接着 INSERT 拿** —— 下一条 SQL 一执行就没了

---

## 12. 命令行直接查库

不进 Python，一行看结果：

```bash
python -c "import sqlite3;c=sqlite3.connect('puzzle.db');print(c.execute('SELECT * FROM puzzles').fetchall())"
```

看表结构：

```bash
python -c "import sqlite3;c=sqlite3.connect('puzzle.db');print([r[1] for r in c.execute('PRAGMA table_info(puzzles)')])"
```

看有哪些表：

```bash
python -c "import sqlite3;c=sqlite3.connect('puzzle.db');print([r[0] for r in c.execute(\"SELECT name FROM sqlite_master WHERE type='table'\")])"
```
