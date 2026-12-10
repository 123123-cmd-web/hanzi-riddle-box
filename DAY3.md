# Day 3 验收清单

> 配套 `DAY1.md`、`DAY2.md` 使用。
> 用法：每完成一项就打勾。**打不了勾的，不要往下走**——后面模块都建在前面之上。

---

## 进度总览

| 模块 | 目标 | 预计 | 状态 |
| --- | --- | --- | --- |
| A | 让数据活过重启（SQLite） | 2.5 h | ☐ |
| B | 用 ORM 代替手写 SQL（SQLAlchemy） | 3 h | ☐ |
| C | 拆文件，把 149 行变成 6 个文件 | 2.5 h | ☐ |

顺序不能跳。A 让你尝到"手写 SQL 有多烦"，B 才显得爽；B 让你尝到"业务逻辑和路由混在一起有多乱"，C 才显得必要。

---

## 开工前：五分钟盘点

**你现在有什么**（Day 2 结束时）：

- 10 个接口，全写在 `main.py` 里，共 149 行
- 两个内存字典：`_puzzles`、`_favorites`
- 两个号码机：`_ids`、`_fav_ids`
- Pydantic 模型 6 个，在 `schemas.py` 里
- AI 接口 1 个，能真的连上 DeepSeek

**你有三个已知问题**（今天就顺手解决掉）：

| # | 问题 | 现象 | 今天在哪解决 |
| --- | --- | --- | --- |
| 1 | 数据一重启就没 | 改个代码，reload 一下，8 条谜题全清零 | 模块 A |
| 2 | `hint`、`hint_count` 进得来出不去 | POST 时传了，返回里看不见 | 模块 A（建表时被迫面对） |
| 3 | 同一个谜题能重复收藏 | 连点两次，两条一模一样的记录 | 模块 A（加唯一约束） |

问题 1 你已经踩了 4 次。今天开始，它不会再发生。

**装依赖**（现在就装，别等到模块 B 才发现没装）：

```bash
pip install "sqlalchemy>=2.0"
```

装完确认：

```bash
python -c "import sqlalchemy; print(sqlalchemy.__version__)"
```

应该看到 `2.0.x`。如果看到 1.4，说明装错了，`pip install -U sqlalchemy` 重来。

---

## 模块 A：让数据活过重启

### 为什么先学手写 SQL

你可能会问：直接上 ORM 不行吗？

行，但你会**永远不知道为什么需要 ORM**。就像先用计算器、再学四则运算，你只会觉得"这东西多余"。

所以今天上午：**用 Python 标准库自带的 `sqlite3`，一个字母的框架都不用。** 下午再换 ORM，那时候你才知道它到底帮你省了什么。

`sqlite3` 是 Python 自带的，不用装、不用起服务、不用配账号密码，**整个数据库就是一个文件**。

### 要做什么

**第一步：建数据库文件**

在项目里新建 `db_raw.py`（先叫 raw，下午换成正式的）：

```python
import sqlite3

conn = sqlite3.connect("puzzle.db")
cursor = conn.cursor()

cursor.execute("""
    CREATE TABLE IF NOT EXISTS puzzles (
        id          INTEGER PRIMARY KEY AUTOINCREMENT,
        word        TEXT    NOT NULL,
        difficulty  TEXT    NOT NULL DEFAULT 'easy',
        hint_count  INTEGER NOT NULL DEFAULT 1,
        answer      TEXT,
        hint        TEXT,
        created_at  TEXT    NOT NULL
    )
""")

cursor.execute("""
    CREATE TABLE IF NOT EXISTS favorites (
        id          INTEGER PRIMARY KEY AUTOINCREMENT,
        puzzle_id   INTEGER NOT NULL UNIQUE,
        created_at  TEXT    NOT NULL,
        FOREIGN KEY (puzzle_id) REFERENCES puzzles(id)
    )
""")

conn.commit()
conn.close()
```

跑一次 `python db_raw.py`，项目目录会多出一个 `puzzle.db` 文件。**那就是你的数据库**，用记事本打开能看到里面一半是乱码一半是明文——正常的。

**第二步：把 7 个接口逐个换成 SQL**

这一步没什么捷径，就是查表、插表、删表。给你一张对照表：

| 原来的 Python 写法 | 换成 SQL |
| --- | --- |
| `_puzzles[new_id] = item` | `INSERT INTO puzzles (...) VALUES (?, ?, ...)` |
| `_puzzles[puzzle_id]` | `SELECT * FROM puzzles WHERE id = ?` |
| `len(_puzzles)` | `SELECT COUNT(*) FROM puzzles` |
| `list(_puzzles.values())` | `SELECT * FROM puzzles LIMIT ?` |
| `del _favorites[fav_id]` | `DELETE FROM favorites WHERE id = ?` |

`?` 是**占位符**，值单独传进去。**绝对不要用 f-string 拼 SQL**，那叫 SQL 注入，是最经典的安全漏洞。数据库会帮你把值当成"值"而不是"代码"。

**第三步：删掉旧东西**

`_puzzles`、`_ids`、`_favorites`、`_fav_ids`——四个全部删掉。留着只会在旁边捣乱，出现"我明明存了怎么查不到"的鬼故事。

### 验收标准

**A1 重启后数据还在（今天的核心目标）**

- [ ] `POST /puzzles` 建 3 条谜题
- [ ] `GET /puzzles/count` 返回 `{"total": 3}`
- [ ] **按 `Ctrl + C` 停掉 uvicorn，重新启动**
- [ ] 再次 `GET /puzzles/count`，**还是 3**

> 这一条过了，你今天最大的问题就解决了。之前每次 reload 清零，是因为数据活在 Python 进程的内存里，进程一死就跟着死；现在数据活在磁盘文件里，进程死了它还躺着。

---

**A2 `hint` 和 `hint_count` 能进能出**

- [ ] `POST /puzzles`，body 里带上 `"hint": "和水有关"` 和 `"hint_count": 2`
- [ ] 返回的 body 里 **同时能看到这两个字段**
- [ ] `PuzzleResponse` 里已经补上了这两个字段

> 这就是 Day 2 挂了一整天的 bug。补的时候注意：`hint_count` 在 `PuzzleRequest` 里是 `int`，在 `PuzzleResponse` 里也建议给默认值，因为老数据可能没有这个字段。写数据库时同理——建表语句里给了 `DEFAULT 1`，就是为这个。

---

**A3 收藏重复提交要被挡住**

- [ ] 对同一个谜题 `POST /favorites` 两次
- [ ] 第二次**不能**返回 201，应该是 **409 冲突**
- [ ] 数据库里确实只有一条记录

> 这是数据库比字典强的地方：`UNIQUE` 约束是**数据库层**的硬规则，绕过你的代码也挡得住。Python 里抛的异常叫 `sqlite3.IntegrityError`，你要 `try/except` 抓住它，转成 409。

---

**A4 收藏不存在的谜题还是 404**

- [ ] `POST /favorites`，body 填 `{"puzzle_id": 99999}`
- [ ] 返回 **404**，不是 500

> SQLite 的外键约束**默认是关着的**，要手动开：每次连库后执行 `PRAGMA foreign_keys = ON`。不开的话，你能收藏一个根本不存在的谜题，而且数据库一声不响。这个坑必须先知道。

---

**A5 表结构确认**

- [ ] 用命令行进数据库看一眼：`python -c "import sqlite3; c=sqlite3.connect('puzzle.db'); print(c.execute('SELECT * FROM puzzles').fetchall())"`
- [ ] 能看懂输出的每一列对应你建的哪个字段

> 会用这个命令，以后排查"数据到底存没存进去"就不用瞎猜了。

### 卡住了怎么办

| 现象 | 原因 |
| --- | --- |
| 插入了但查不到 | 忘了 `conn.commit()`。sqlite3 默认要手动提交，不提交等于没写 |
| `ProgrammingError: SQLite objects created in a thread...` | FastAPI 是多线程的，连库要加 `check_same_thread=False` |
| 收藏不存在的谜题也成功了 | `PRAGMA foreign_keys = ON` 没开 |
| 报 `UNIQUE constraint failed` 但没被抓住 | `except` 写在了 `commit()` 外面，异常在提交时才抛 |
| 重复跑 `db_raw.py` 报"表已存在" | 用了 `CREATE TABLE` 而不是 `CREATE TABLE IF NOT EXISTS` |
| `puzzle.db` 被 git 提交了 | 记得往 `.gitignore` 加 `*.db` |

### 为什么这条重要

Day 2 你写的是"玩具"——进程一停，一切归零。今天之后，它是"程序"。

面试官问"你的数据存哪"，答"内存字典"和答"SQLite + 外键约束"，是两个段位。

---

## 模块 B：用 ORM 代替手写 SQL

### 先看痛在哪

模块 A 做完，你的代码大概长这样（简化）：

```python
cursor.execute("SELECT * FROM puzzles WHERE id = ?", (puzzle_id,))
row = cursor.fetchone()
if row is None:
    raise HTTPException(404, f"谜题 {puzzle_id} 不存在")
item = {"id": row[0], "word": row[1], "difficulty": row[2], ...}
```

烦在三个地方：

1. **`row[0]`、`row[1]` 这种下标**——数到第 5 个字段你就记不住了，改表结构时全部要重数
2. **表名、字段名写在字符串里**——拼错了不报错，运行时才炸
3. **每个接口都要 `connect` / `commit` / `close`**——写 8 遍

ORM 就是来解决这三件事的：**让你用操作 Python 对象的方式操作数据库。**

### 要做什么

**第一步：建 `db.py`**

```python
from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker

engine = create_engine(
    "sqlite:///puzzle.db",
    connect_args={"check_same_thread": False},
)
SessionLocal = sessionmaker(bind=engine)


class Base(DeclarativeBase):
    pass
```

**第二步：把表定义成类**

在 `schemas.py` 里（或者新建 `orm_models.py`）：

```python
from sqlalchemy import String, ForeignKey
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


class Favorite(Base):
    __tablename__ = "favorites"

    id: Mapped[int] = mapped_column(primary_key=True)
    puzzle_id: Mapped[int] = mapped_column(ForeignKey("puzzles.id"), unique=True)
    created_at: Mapped[str]
```

`Mapped[str]` 这一行同时干了两件事：**告诉 Python 类型是什么，告诉数据库列是什么类型**。这就是 ORM 的核心思想——一份声明，两边都认。

**第三步：写一个 `get_db` 依赖**

这是 Day 2 学的 `Depends` 真正发光的地方：

```python
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
```

注意这里是 `yield` 不是 `return`。含义是：**`yield` 之前是"请求开始前"执行，`yield` 之后是"请求结束后"执行**。所以每个请求自动开一个数据库连接，用完自动关掉，你一句 `close()` 都不用写。

用法：

```python
@app.get("/puzzles/{puzzle_id}")
def get_puzzle(db: Session = Depends(get_db), puzzle: Puzzle = Depends(get_puzzle_or_404)):
    return puzzle
```

**第四步：把 SQL 换成 ORM 方法**

| 手写 SQL | ORM |
| --- | --- |
| `SELECT * FROM puzzles WHERE id = ?` | `db.get(Puzzle, puzzle_id)` |
| `SELECT * FROM puzzles LIMIT 10` | `db.scalars(select(Puzzle).limit(10)).all()` |
| `INSERT INTO puzzles ...` | `db.add(obj)` + `db.commit()` |
| `DELETE FROM favorites WHERE id = ?` | `db.delete(obj)` + `db.commit()` |

有个规律：**读操作不需要 `commit`，写操作必须 `commit`**。忘了 commit，改了半天一看没生效——这是 ORM 第一坑。

### 验收标准

**B1 代码里再也找不到裸 SQL 字符串**

- [ ] 在项目里搜 `SELECT`、`INSERT`、`DELETE FROM`，**一处都没有**（`db_raw.py` 除外，那个留着当教材，最后删掉）
- [ ] 所有数据库操作都通过 `db.get()` / `db.add()` / `db.delete()` / `select()` 完成

---

**B2 每个请求的数据库连接都被关掉了**

- [ ] `get_db` 用的是 `try / yield / finally` 结构
- [ ] **故意把 `finally: db.close()` 注释掉**，重启服务，连续调 20 次接口
- [ ] 观察有没有报错或变慢（SQLite 连接数上限不高，很快会露馅）
- [ ] 改回来

> 这一步是自证：确认 `finally` 那块真的在跑。**依赖里的 `yield` 后面的代码一定会执行**，哪怕接口里面抛了异常。

---

**B3 接口行为完全没变**

- [ ] 把 Day 2 的验收标准快速过一遍（A1-A5、B1-B3）
- [ ] 全部依然通过

> 重构的铁律：**改内部实现，不改外部行为。** 如果某个接口的行为变了，那不是重构，是引入 bug。

---

**B4 能说清 ORM 到底帮你做了什么**

- [ ] 不看笔记，口头说出至少三条：不用数字下标、不用手写 `commit`/`close`、字段名拼错会提前报错

> 这条看着虚，但面试必问。答不上来说明你只是照抄了代码。

### 为什么这条重要

`sqlalchemy` 是 Python 后端岗位出现频率最高的库之一，和 `SQLAlchemy` 并列的还有 `Django ORM`。

更实际的是：**换数据库不用改业务代码**。今天用 SQLite，将来上线换 PostgreSQL，只改 `create_engine` 那一行字符串，其他一行不动。这就是抽象的价值。

---

## 模块 C：拆文件

### 先看痛在哪

`main.py` 现在 149 行，还能忍。但你今天加了数据库，马上会到 300 行。

再往后：用户认证、点赞、评论、AI 出谜……全塞一个文件，你会开始遇到这些：

- 找一个接口要滚三屏
- 两个接口改名冲突
- 想单独测试收藏功能，得把整个文件跑起来

**分层的本质，是让"改一处"不会波及"另一处"。**

### 要做什么

目标结构：

```
fastapi-day1/
├── main.py              # 只剩 20-30 行：建 app、挂路由
├── db.py                # 数据库连接
├── models.py            # ORM 表定义
├── schemas.py           # Pydantic 请求/响应模型
├── crud.py              # 所有"对数据库的操作"集中在这
├── routers/
│   ├── __init__.py
│   ├── puzzles.py       # /puzzles 相关
│   ├── favorites.py     # /favorites 相关
│   └── ai.py            # /ai 相关
└── puzzle.db
```

**注意 `schemas.py` 和 `schemas.py` 的分工**，这是最容易混的：

| 文件 | 装什么 | 给谁看 |
| --- | --- | --- |
| `schemas.py` | ORM 类，对应**数据库表** | 数据库 |
| `schemas.py` | Pydantic 类，对应**HTTP 请求响应** | 前端 |

两者长得像，但职责完全不同。**表结构可以变，接口形状不该跟着变**——所以必须分开。你现在把 `PuzzleRequest` 和 `PuzzleResponse` 都放在 `schemas.py` 里，可以趁今天改成 `schemas.py`。

**`routers` 的写法**（拿收藏做例子）：

```python
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

router = APIRouter(prefix="/favorites", tags=["收藏"])

@router.post("", response_model=FavoriteResponse, status_code=201)
def create_favorite(...):
    ...
```

然后在 `main.py` 里挂上去：

```python
from routers import puzzles, favorites, ai

app.include_router(puzzles.router)
app.include_router(favorites.router)
app.include_router(ai.router)
```

`prefix="/favorites"` 的意思是：这个文件里所有路由，路径前面自动加 `/favorites`。原来写 `@app.post("/favorites")`，现在写 `@router.post("")`。

`tags=["收藏"]` 是给 `/docs` 分组的——分完之后文档会长得专业很多，一眼能看出模块划分。

### 验收标准

**C1 `main.py` 瘦到 30 行以内**

- [ ] `main.py` 里**没有任何一个业务接口函数**
- [ ] 只剩：建 `app`、`include_router`、可能还有 `GET /` 这个根路由

---

**C2 `/docs` 完好，而且更好看了**

- [ ] 10 个接口一个不少
- [ ] 接口按 **谜题 / 收藏 / AI** 三组分开显示（靠 `tags`）
- [ ] 每个接口点开，参数和响应模型都还在

> 如果 `/docs` 里接口少了，八成是 `include_router` 漏了一个，或者 `prefix` 写重了导致路径变成 `/favorites/favorites`。

---

**C3 每个文件职责单一**

- [ ] 能一句话说清每个文件干什么（说不清就是拆错了）
- [ ] `crud.py` 里的函数**不出现 `HTTPException`**（那是 HTTP 层的事，不该污染数据层）

> 这条是分层的精髓：`crud.py` 只管"查/存"，不管"要不要 404"。它返回 `None` 就行，由路由层决定抛什么。

---

**C4 `GET /` 还能访问**

- [ ] 访问 `http://127.0.0.1:8000/` 依然返回 `{"message": "Hello FastAPI", ...}`

> 拆完最常见的翻车：根路由忘了搬，或者 `app` 被导入了两次导致路由重复注册。

### 为什么这条重要

这是**从"能跑"到"能维护"**的分界线。

面试官看你的 GitHub，第一眼看的就是目录结构。一个 300 行的 `main.py` 和一个有 `routers/`、`crud.py`、`schemas.py` 的项目，印象差一个档。

而且分层之后，Day 4 加新功能会明显变快——这也是你自己能感觉到的收益。

---

## 今天不做

明确划掉，避免贪多：

- ❌ Alembic 数据库迁移 —— 现在改表结构直接删 `puzzle.db` 重建，够用
- ❌ 用户认证、JWT、密码加密 —— Day 5 以后
- ❌ 前端页面 —— `/docs` 依然是你的前端
- ❌ Docker、云服务器部署 —— Day 4 以后
- ❌ pytest 正式测试框架 —— `practice.py` 那种手写断言够用
- ❌ Redis 缓存、消息队列 —— 别想

**六个"不做"比三个"要做"更重要。** 现在最该防的还是摊子铺太大。

---

## 如果还有余力（可选，不做也行）

按价值排序：

1. **把 key 搬进 `.env`，建 `.env.example`** —— 15 分钟，为了简历项目能被别人跑起来
2. **加 `POST /ai/puzzle`** —— 给一个汉字，让 AI 出完整谜题（谜面 + 提示），存进数据库。这是整个项目最像"产品"的功能
3. **`bench.py` 改测数据库版** —— 看看加了数据库之后，并发性能掉多少

第 1 条最划算，建议做。第 2 条最有趣，但会花 1 小时以上。

---

## 通用自查：三个问题

每次写完一个接口，问自己三句：

1. **客人能交上来吗？** → 检查 `schemas.py` 里的 Request 模型
2. **我存下来了吗？** → 检查 `db.add()` + `db.commit()`
3. **客人能看到吗？** → 检查 Response 模型

第 2 句今天升级了：以前是"字典里有没有"，现在是"**commit 了没有**"。忘 commit 不报错，只是数据凭空消失——和 Day 2 那个字段消失的坑一样阴险。

---

## 完成标志

今天真正做完的标准，不是"看完教程"，而是：

- [ ] 停掉服务、重启、数据还在
- [ ] 项目里搜不到任何裸 SQL 字符串
- [ ] `main.py` 不超过 30 行，10 个接口全部正常
- [ ] `/docs` 上接口按模块分组显示
- [ ] `.gitignore` 里有 `*.db` 和 `.env`
- [ ] 我能说清 `schemas.py` 和 `schemas.py` 为什么不能合并

六条都能做到，Day 3 就算过了。

---

## Day 4 预告

做完今天，项目已经是"完整可运行的后端"了。Day 4 的重心会从「写代码」转向「让它像个产品」：

- 用户注册登录（JWT）—— 让收藏归个人所有
- 简单的错误处理中间件 —— 统一错误格式
- 部署上线 —— 让别人能用网址访问到

那时候才算真正能写进简历。
