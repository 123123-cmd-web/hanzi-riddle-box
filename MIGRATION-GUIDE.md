# 数据库迁移速查：改一张表的约束

> 配套 `DAY4.md` 的 B 部分使用。脚本：`migrate_day4.py`。
> 这次迁移的对象是 `favorites` 表，数据库是 `puzzle.db`。

---

## 1. 要解决的问题

`favorites` 原来把 `UNIQUE` 写在 `puzzle_id` 一列上，规矩变成了「**全世界**同一条谜题只能被收藏一次」。加上用户之后，规矩应该是「**每个用户**各收藏一次」。

| 场景 | 改之前 | 改之后 |
| --- | --- | --- |
| alice 收藏谜题 1 | 成功 | 成功 |
| bob 收藏谜题 1 | **409** | 成功 |
| alice 再收藏谜题 1 | 409 | 409 |

中间那一行就是这次迁移的全部意义。

**根因**：旧表里没有「谁」这一列。没有 `user_id`，就没法区分「谁收藏的」，唯一约束只能落在谜题上。

---

## 2. 为什么不能直接改

想在已有的表上补一个 `UNIQUE`，三种写法全都不行（实测）：

```sql
-- ① 直接加约束
ALTER TABLE favorites ADD CONSTRAINT uq UNIQUE (user_id, puzzle_id);
-- OperationalError: near "UNIQUE": syntax error

-- ② 先加列，再补约束
ALTER TABLE favorites ADD COLUMN user_id INTEGER NOT NULL DEFAULT 1;
-- 加列成功
ALTER TABLE favorites ADD UNIQUE (user_id, puzzle_id);
-- OperationalError: near "UNIQUE": syntax error

-- ③ 把自动生成的唯一索引删掉
DROP INDEX sqlite_autoindex_favorites_11;
-- OperationalError: index associated with UNIQUE or PRIMARY KEY
--                 constraint cannot be dropped
```

原因：`UNIQUE` 是**写在建表语句里**的规矩，不是可以后挂的配件。

### `ALTER TABLE` 的能力边界

| 能做 | 不能做 |
| --- | --- |
| `RENAME TO` 改表名 | 改列的类型 |
| `RENAME COLUMN` 改列名 | 改 `NOT NULL` |
| `ADD COLUMN` 加列 | **加 / 删 `UNIQUE`** |
| `DROP COLUMN` 删列（3.35+） | 加 / 删 `FOREIGN KEY` |

改不了，就只能重建。

### 顺带一个差别：`origin` 决定索引能不能删

`PRAGMA index_list` 的 `origin` 列：

| 值 | 来源 | 能不能 `DROP INDEX` |
| --- | --- | --- |
| `c` | `CREATE INDEX` 显式创建 | 能 |
| `u` | 建表语句里的 `UNIQUE` 约束自动生成 | **不能**，只能重建表 |
| `pk` | 主键 | 不能 |

`users.username` 那条是 `c`（SQLAlchemy 把 `unique=True` + `index=True` 合并成了一个 `CREATE UNIQUE INDEX`），运气好。
`favorites.puzzle_id` 那条是 `u`，删不掉。

---

## 3. 迁移四步

```
① 建新表 favorites_new      → 结构是想要的
② 搬数据 INSERT ... SELECT  → 顺手给旧数据补上 user_id
③ 删掉旧表 favorites        → DROP TABLE
④ 改名 favorites_new → favorites
```

**顺序不能乱**。反过来先删旧表，数据就没了。

搬数据是唯一有风险的一步：旧数据没有 `user_id`，得**替它做决定**。这次决定是「统一归给 1 号用户 alice」。

---

## 4. 四步对应的 SQL

### ① 建新表

```sql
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
```

关键三行：

- `user_id INTEGER NOT NULL` —— 新列，不允许为空
- `FOREIGN KEY (user_id) REFERENCES users (id)` —— 指向 `users` 表
- `CONSTRAINT ... UNIQUE (user_id, puzzle_id)` —— **两列的组合**唯一

### ② 搬数据

```sql
INSERT INTO favorites_new (id, user_id, puzzle_id, created_at, updated_at)
SELECT id, 1, puzzle_id, created_at, updated_at
FROM favorites
```

`SELECT` 里那个 `1` 不是从旧表读的，是**写死的**。这就是「替旧数据决定归属」。

搬完立刻核对行数：

```python
moved = conn.execute("SELECT COUNT(*) FROM favorites_new").fetchone()[0]
if moved != before_count:
    raise RuntimeError(f"搬过来的行数不对：期望 {before_count}，实际 {moved}")
```

### ③ 删旧表

```sql
DROP TABLE favorites
```

### ④ 改名

```sql
ALTER TABLE favorites_new RENAME TO favorites
```

---

## 5. 脚本骨架（以后能直接套）

```python
conn = sqlite3.connect(DB_PATH)
conn.isolation_level = None          # 关掉自动提交，手动管事务

# 幂等检查：迁移过就退出，防止跑第二次把数据搞坏
if "user_id" in column_names(conn, "favorites"):
    return

shutil.copy2(DB_PATH, BACKUP_PATH)   # 先备份

conn.execute("PRAGMA foreign_keys = OFF")   # 必须在 BEGIN 之前
try:
    conn.execute("BEGIN")
    conn.execute(NEW_TABLE_SQL)             # ① 建
    conn.execute(INSERT_SQL, (OWNER_ID,))   # ② 搬
    # 核对行数 ...
    conn.execute("DROP TABLE favorites")    # ③ 删
    conn.execute("ALTER TABLE favorites_new RENAME TO favorites")  # ④ 改名
    conn.execute("COMMIT")
except Exception:
    conn.execute("ROLLBACK")
    raise
```

三个设计要点：

| 设计 | 为什么 |
| --- | --- |
| 先备份 | 结构改动不可逆，出事了靠它还原 |
| 全包在一个事务里 | SQLite 的建表/删表**也受事务保护**，任一步失败可整体撤销 |
| 幂等检查 | 跑第二遍时看一眼就退出，不会重复搬数据 |

---

## 6. 六个坑

**① `PRAGMA foreign_keys` 在事务内设置无效**

```python
conn.execute("PRAGMA foreign_keys = OFF")   # 必须在 BEGIN 之前
conn.execute("BEGIN")
```

SQLite 文档明确写了：事务内的 `PRAGMA foreign_keys` 是 no-op。写反了不报错，只是静默忽略。

（顺带：SQLite 默认就是 `foreign_keys=OFF`，这行可有可无，显式写是为了不依赖默认值。）

**② `create_all()` 不会帮你改已有表**

改完 `db_models.py` 里的 `Favorite` 类，跑 `Base.metadata.create_all(engine)` —— **什么都不会发生**。

它的规矩是「只建不存在的表」。`favorites` 已存在，它一个字段都不碰，也不报错。然后写接口时会收到：

```
sqlite3.OperationalError: table favorites has no column named user_id
```

**这就是为什么必须写迁移脚本，不能靠 `create_all`。**

**③ 用纯 `sqlite3`，不要用 ORM**

迁移时 `db_models.py` 里的模型还是**旧的**（只有 3 个字段）。用 ORM 去写新表结构，等于用错的图纸施工。纯 SQL 不依赖任何模型定义，最安全。

**④ 迁移脚本要放在项目根目录**

它要 `import` 或者读取 `puzzle.db`，路径基于 `Path(__file__).parent`。放进 `routers/` 会打乱分层，也没意义——它不处理任何 URL。

**⑤ 备份文件名要带时间戳**

```python
BACKUP_PATH = DB_PATH.with_name(f"{DB_PATH.name}.bak-{datetime.now():%Y%m%d-%H%M%S}")
```

固定名字会被第二次跑覆盖掉，第一次的退路就没了。

**⑥ `AUTOINCREMENT` 会让 id 永不复用**

新表保留了 `AUTOINCREMENT`。删掉 id 最大的记录后，新插入的 id 不会重新用那个号，而是继续往上走。普通 `INTEGER PRIMARY KEY` 会复用。

两者都能用，`AUTOINCREMENT` 更保守。

---

## 7. 出事了怎么退回去

备份文件 `puzzle.db.bak-YYYYMMDD-HHMMSS` 是**迁移前那一刻的整库快照**。程序不会读它。

```powershell
del puzzle.db
ren puzzle.db.bak-20261208-xxxxxx puzzle.db
```

⚠️ **退回会丢掉迁移之后新产生的数据**。备份是快照，之后 alice 再收藏的东西都不在里面。

所以：**跑完 B 部分所有测试、确认收藏功能正常之后，才删备份。** 在那之前它是唯一退路。

---

## 8. 以后再遇到结构改动，先查这张表

| 想做的改动 | 怎么做 |
| --- | --- |
| 加一列 | `ALTER TABLE t ADD COLUMN c TYPE`（可直接改） |
| 删一列 | `ALTER TABLE t DROP COLUMN c`（SQLite 3.35+，可直接改） |
| 改列名 | `ALTER TABLE t RENAME COLUMN a TO b`（可直接改） |
| 改表名 | `ALTER TABLE t RENAME TO t2`（可直接改） |
| **加 / 删 `UNIQUE`** | **重建表** |
| **加 / 删 `FOREIGN KEY`** | **重建表** |
| **改列类型** | **重建表** |
| **改 `NOT NULL`** | **重建表** |

规律：**只动「有哪些列」的，能直接改；动「列的规矩」的，必须重建。**

---

## 9. 验收清单

迁移跑完，五项都要对：

```sql
-- ① user_id 在不在，是不是 NOT NULL
PRAGMA table_info(favorites);
--   期望：user_id 的 notnull = 1

-- ② 索引覆盖是不是两列
PRAGMA index_list(favorites);
PRAGMA index_info('sqlite_autoindex_favorites_1');
--   期望：unique = 1，覆盖 ['user_id', 'puzzle_id']

-- ③ 数据还在不在，归属对不对
SELECT f.id, u.username, f.puzzle_id
FROM favorites f JOIN users u ON u.id = f.user_id;
--   期望：能看到「alice 收藏了 谜题1」

-- ④ 复合唯一真的生效吗（在副本上试，别动真库）
--   alice 收藏谜题 1  → 应被拒
--   bob   收藏谜题 1  → 应成功

-- ⑤ 备份文件在不在
--   puzzle.db.bak-YYYYMMDD-HHMMSS
```

---

## 10. 附带改造：收藏接口的鉴权

数据层迁完了，还得让接口层知道「现在是谁」。否则 `user_id` 没地方填。

### 三个接口各改一处

| 接口 | 之前 | 之后 |
| --- | --- | --- |
| `POST /favorites` | 谁都能调，收藏不属于任何人 | 加 `current_user`，`user_id` 从门卫取 |
| `GET /favorites` | 返回**所有人**的收藏 | 加 `where(user_id == current_user.id)` |
| `DELETE /favorites/{id}` | 能删**任何人**的收藏 | 查询条件里带上 `user_id`，别人的当作不存在 |

### 依赖链长这样

```python
def get_my_favorite_or_404(
    fav_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Favorite:
    fav = db.scalar(
        select(Favorite).where(
            Favorite.id == fav_id,
            Favorite.user_id == current_user.id,   # ← 关键就在这一行
        )
    )
    if fav is None:
        raise HTTPException(status_code=404, detail=f"收藏{fav_id}不存在")
    return fav
```

`delete_favorite` 自己不用写任何判断——它拿到的 `fav` 已经是「我自己的收藏」了。别人那几条，在查询阶段就被过滤掉了。

### 越权为什么返回 404，不是 403

```
alice 删 4 号收藏 → 403 禁止访问   ← 等于告诉她“4 号存在，只是不是你的”
alice 删 4 号收藏 → 404 不存在     ← 她分不清“没有这个 id”和“这是别人的”
```

对 alice 来说，全世界的收藏只有两种：**我的** 和 **不存在的**。这样就不会通过试探 id 摸出别人的数据。

同理，查询条件直接写进 SQL，而不是「先查出来再比较」——从源头上就不让别人的记录离开数据库。

### 实测结果

```
不带 token 调三个接口       → 401 × 3
alice 收藏谜题3            → 201
carol 也收藏谜题3          → 201   ← 迁移前是 409
alice 看列表               → [3, 1]
carol 看列表               → [3]
alice 删 carol 的收藏       → 404，carol 那条还在
alice 删自己的             → 204
alice 重复收藏谜题3        → 409
```

### 一个 FastAPI 版本细节

FastAPI 0.165 里 `app.include_router(...)` 不会立刻把路由展开到 `app.routes`，而是先放一个 `_IncludedRouter` 占位对象，等生成 OpenAPI 或收到请求时才解析。

所以列接口要用：

```python
spec = app.openapi()
for path, ops in spec["paths"].items():
    ...
```

遍历 `app.routes` 会看到占位对象，误以为接口丢了。

---

## 11. 一句话记住

**SQLite 改不了「规矩」，只能重写一张表。** 重建的四个动作永远是：建新的、搬过去、删旧的、改个名。
