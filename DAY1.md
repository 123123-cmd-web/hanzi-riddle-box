# Day 1 · FastAPI 上手包

环境已经建好了，**你不需要安装任何东西**：`D:\fastapi-day1\.venv`（Python 3.12.15 + FastAPI 0.165.0 + Pydantic 2.14.4 + Uvicorn 0.54.0），依赖也装完了。

今天的目标不是"看完一篇文章"，而是**让一个能用的服务在你手上跑起来，并且你看得懂每一行**。

---

## 今天的四条验收标准

| # | 验收 | 怎么证明 |
|---|---|---|
| 1 | 服务跑起来了 | 浏览器能打开 `http://127.0.0.1:8000/docs` |
| 2 | 能解释 `main.py` 每一行 | 第 2 步的表格你能自己讲一遍 |
| 3 | 会用 `/docs` 手动测接口 | 第 3 步的 5 次点击做完，含 404 和 422 |
| 4 | 语法地基过关 | `python practice.py` 输出 `7 PASS / 0 FAIL` |

按顺序做，大约 3 小时。**不要跳步**，第 4 步过不了就先别学路由。

---

## 目录里都是什么

| 文件 | 你要对它做什么 |
|---|---|
| `main.py` | 先读懂，再改（第 5 步三题） |
| `schemas.py` | 先读懂，再改（第 5 步题 1） |
| `practice.py` | 直接跑，看 7 个 PASS |
| `run.bat` | 双击它启动服务 |
| `requirements.txt` | 别动，重装环境时才用 |
| `DAY1.md` | 就是你正在读的这份 |

---

## 第 1 步：跑起来（5 分钟）

**最简单的办法：双击 `run.bat`。**

想手敲命令（推荐，练手感）：

```powershell
cd D:\fastapi-day1
.venv\Scripts\activate
uvicorn main:app --reload
```

成功的标志：

```
INFO:     Uvicorn running on http://127.0.0.1:8000 (Press CTRL+C to quit)
INFO:     Started reloader process
INFO:     Application startup complete.
```

然后浏览器打开 **http://127.0.0.1:8000/docs**

> 我只在测试时临时起过一次服务，已经关掉了。现在 8000 端口是空的，你可以直接用。

### 三个必须先弄懂的东西

- **`main:app`** = `main.py` 这个文件里的变量 `app`。uvicorn 靠这个字符串找到你的应用，所以 `app = FastAPI(...)` 那一行不能改名。
- **`--reload`** = 改代码自动重启。**只在开发时用**，上线必须去掉。
- **`/docs`** = FastAPI 自动生成的测试页面。你没写一行前端，但每个接口都能在这里点按钮直接发请求。**这是你接下来两个月最常看的页面。**

### 环境是怎么建的（只记录，今天不用执行）

```powershell
uv venv .venv --python 3.12
.venv\Scripts\activate
uv pip install -r requirements.txt
```

判断环境对不对，只看一条：终端提示符前面有没有 `(.venv)`。没有就别 `pip install`，否则会装进 conda 的 3.9 里。

---

## 第 2 步：逐行看 main.py（40 分钟，今天最重要）

### A. 模块级：被 import 的那一刻就执行

| 代码 | 做什么 |
|---|---|
| `import itertools` | 提供 `count()`，用来生成自增 id |
| `from datetime import datetime, timezone` | 生成"创建时间" |
| `from typing import Annotated` | 给参数附加元数据，后面写 `Query(ge=1)` 要用 |
| `from fastapi import FastAPI, HTTPException, Query` | 应用类、抛错用、查询参数约束 |
| `from models import PuzzleRequest, PuzzleResponse` | 自己写的两个数据模型 |
| `app = FastAPI(title=..., version=...)` | **整个应用就这一个对象**，`main:app` 指的就是它 |
| `_puzzles: dict[int, dict] = {}` | 内存版"数据库"，进程一重启就清空 —— 今天够用，明天换 SQLite |
| `_ids = itertools.count(1)` | 计数器：每次 `next()` 给 1、2、3…… |

### B. 装饰器到底在干什么

```python
@app.get("/")
def read_root():
    ...
```

`@app.get("/")` 不是"调用"，是**登记**：

1. 模块被 import 时，装饰器把下面这个函数登记进 `app` 的路由表；
2. 之后有人请求 `GET /`，FastAPI 才去路由表里找到它并执行。

所以：**路由函数里不要写耗时的初始化**，它每次请求都会跑一遍。

### C. 五个接口，逐个看

**1. `GET /`**

```python
def read_root():
    return {"message": "Hello FastAPI", "docs": "/docs"}
```

返回 dict → FastAPI 自动序列化成 JSON，状态码默认 200。你**不需要** `json.dumps`。

**2. `GET /puzzles`（列表 + 查询参数）**

```python
def list_puzzles(
    limit: Annotated[int, Query(ge=1, le=100)] = 10,
    difficulty: str | None = None,
):
```

- `limit` 不是路径的一部分，所以它是**查询参数**：`/puzzles?limit=5`
- `Annotated[int, Query(ge=1, le=100)]` = 必须是 1–100 的整数，超了直接 422，函数根本不会被调用
- `difficulty: str | None = None` = 可选参数，不传就是 `None`
- 最后 `items[:limit]` 直接切片，实现分页

**3. `GET /puzzles/count`**

```python
@app.get("/puzzles/count")
def count_puzzles():
    return {"total": len(_puzzles)}
```

**注意它的位置**：它在 `/puzzles/{puzzle_id}` 的**上面**。顺序反了就会出问题（第 5 步题 2 会让你亲手验证）。

**4. `GET /puzzles/{puzzle_id}`（路径参数 + 抛错）**

```python
def get_puzzle(puzzle_id: int):
    item = _puzzles.get(puzzle_id)
    if item is None:
        raise HTTPException(status_code=404, detail=f"谜题 {puzzle_id} 不存在")
    return item
```

- `puzzle_id: int` = 路径参数。注解成 `int` 后 FastAPI 自动把 `"1"` 转成 `1`；传 `/puzzles/abc` 直接 422
- **资源不存在要 `raise HTTPException`**，不要 `return {"error": ...}`。状态码才是给机器看的，body 是给人看的

**5. `POST /puzzles`（请求体 + 创建）**

```python
@app.post("/puzzles", response_model=PuzzleResponse, status_code=201)
def create_puzzle(req: PuzzleRequest):
```

- `req: PuzzleRequest` = 请求体。Pydantic 先校验，**通过了才进函数**，所以函数体里不用写任何 if 判断
- `status_code=201` = 创建成功用 201，不是 200
- `response_model=PuzzleResponse` = 只返回模型里声明过的字段。以后加了密码哈希、内部字段，靠这个挡住

---

## 第 3 步：在 /docs 上点 5 次（20 分钟）

打开 `/docs`，每个接口都有 **Try it out → Execute**。

| # | 操作 | 期望 |
|---|---|---|
| 1 | `GET /` → Execute | 200，body 是 `{"message":"Hello FastAPI",...}` |
| 2 | `POST /puzzles`，body 填 `{"word":"梦","difficulty":"hard","hint_count":2}` | **201**，记下返回的 `id` |
| 3 | `GET /puzzles/{puzzle_id}`，填上那个 id | 200，返回刚才那条 |
| 4 | `GET /puzzles/{puzzle_id}`，填 `999` | **404**，detail 是"谜题 999 不存在" |
| 5 | `POST /puzzles`，把 `difficulty` 改成 `"extreme"` | **422** |

### 第 5 次点击的 422，内容长这样（我实测的真实输出）

```json
{"detail":[{"type":"literal_error","loc":["body","difficulty"],
"msg":"Input should be 'easy', 'normal' or 'hard'","input":"extreme"}]}
```

三个字段必须会读：

- `loc` → 错在哪：`body` 里的 `difficulty`
- `msg` → 人话原因
- `input` → 你传了什么

**读懂这三行，以后 90% 的 422 你都能自己定位。**

### 一个反直觉的彩蛋

`POST /puzzles` 里把 `hint_count` 传成字符串 `"2"`，**不会报错**，会变成整数 `2`。我实测：

```
{"word":"谜","hint_count":"2"}  →  201  {"id":2,"word":"谜","difficulty":"easy",...}
```

这就是 Pydantic 的**宽松转换**：能转就转，转不了才报错。所以前端传字符串数字你不用自己转。

---

## 第 4 步：跑自测（10 分钟）

```powershell
cd D:\fastapi-day1
.venv\Scripts\activate
python practice.py
```

期望输出（我跑过的真实结果）：

```
--- 1. 类型注解 ---
PASS  注解不拦运行时的错误类型（传 int 也照跑）
--- 2. Pydantic 宽松转换 ---
PASS  字符串 "2" 被转成整数
--- 3. Pydantic 拦截越界 ---
PASS  difficulty 越界报错
PASS  缺必填字段 word 报错
PASS  word 超过 10 字报错
--- 4. 模型与 dict ---
PASS  model_dump() 得到 dict
PASS  exclude_unset 只留用户真传的字段

结果：7 PASS / 0 FAIL
```

哪一条 FAIL，就回去重点看那一块。这 7 条就是"语法地基"的全部验收点。

---

## 第 5 步：改代码（40 分钟，动手才有用）

改完浏览器里的 `/docs` 会自动刷新（因为有 `--reload`）。

### 题 1：加一个字段，看 `response_model` 的作用

1. 在 `schemas.py` 的 `PuzzleRequest` 里加一行：

```python
hint: str | None = Field(default=None, max_length=50, description="一句提示语")
```

2. 重启后在 `/docs` 里 POST：`{"word":"梦","hint":"月落乌啼"}`
3. **你会发现返回里没有 `hint`。** 想一想为什么。

> 答案在文末。这道题的目的就是让你亲手撞上 `response_model` 的过滤行为。

### 题 2：把路由顺序反过来

1. 把 `count_puzzles` 整个函数**移到** `get_puzzle` 下面
2. 保存，访问 `/puzzles/count`

> 你会拿到 422，说 `count` 不能转成 int。为什么？（答案在文末）

### 题 3：改状态码

把 `@app.post("/puzzles", ..., status_code=201)` 里的 `201` 改成 `200`，看 `/docs` 里 "Successful Response" 的 code 变化。

> 然后想一个问题：既然 200 也能跑通，为什么新建资源要用 201？

---

## 第 6 步：async 判断题（15 分钟）

这五个函数，哪些该写 `async def`？（答案在文末，先自己判断）

```python
# 1
def load_config():
    with open("config.json", encoding="utf-8") as f:
        return json.load(f)

# 2
def make_puzzle(word: str):
    resp = await async_client.chat.completions.create(...)
    return resp

# 3
def make_puzzle(word: str):
    resp = requests.post("https://api.deepseek.com/...", json={...})
    return resp.json()

# 4
def check_answer(guess: str, answer: str):
    return guess.strip() == answer.strip()

# 5
def get_one(puzzle_id: int):
    cur = sqlite3.connect("puzzle.db").cursor()
    return cur.execute("select * from puzzles where id=?", (puzzle_id,)).fetchone()
```

判断口诀（三步，记住就够）：

1. 函数里要不要等 IO？不要 → 普通 `def`
2. 要等，而且库有 `await` 版本 → `async def` + `await`
3. 要等，但手上只有同步库 → 普通 `def`，让 FastAPI 丢线程池。**别硬写 `async def`**

---

## 常见报错对照表

| 现象 | 原因 | 处理 |
|---|---|---|
| `No module named 'fastapi'` | 没激活 venv | 提示符前面必须有 `(.venv)` |
| `[Errno 10048] address already in use` | 8000 被占 | 换端口：`--port 8001` |
| 装包装到了 `miniconda3` | 在 conda base 里 `pip install` | 先 `activate`，再看 `pip -V` 的路径 |
| `/docs` 打不开但终端没报错 | 端口或地址不对 | 看终端那行 URL，原样复制 |
| 改了代码没生效 | 没加 `--reload`，或改了 `.env`/依赖 | 重启 uvicorn |
| 422 但看不懂 | 没读 `loc`/`msg`/`input` | 回头第 3 步 |

---

## 今天明确不用学（别去碰，会劝退）

- 装饰器原理、元类、GIL、多线程模型
- `asyncio.gather`、`TaskGroup`、事件循环源码
- SQLAlchemy / SQLModel / Alembic（明天以后）
- 中间件、CORS、自定义 validator、OAuth2
- Docker、nginx、部署

---

## 明天（第 2 天）

1. 官方 Tutorial：Path Parameters → Query Parameters → Request Body（今天已经用到了，明天系统读一遍补细节）
2. 然后 **Dependencies** —— FastAPI 的灵魂，慢一点
3. 把「汉字谜盒」真正的 `main.py` 接上 DeepSeek，用异步客户端（Step 6 的第 2 题就是它）

---

## 答案

### 题 1

`response_model=PuzzleResponse` 会**按模型的字段过滤**返回值。`PuzzleResponse` 里没有 `hint`，所以哪怕函数返回了也不会出现在响应里。

→ 把 `hint: str | None = None` 也加到 `PuzzleResponse`，再试就能看到。

这就是它的价值：以后数据库模型里有 `password_hash`、`is_deleted` 这类字段，只要不写进 `response_model`，永远漏不出去。

### 题 2

FastAPI 按**声明顺序**匹配路由。`/puzzles/{puzzle_id}` 写在前面时，`/puzzles/count` 会先被它吃掉，`"count"` 转 int 失败 → 422。

→ 固定路径必须写在动态路径**前面**。这也是为什么 `count_puzzles` 原本在 `get_puzzle` 上面。

### 题 3

201 = Created，语义是"服务器新建了一个资源"，配合 `Location` 头能告诉客户端新资源在哪。200 只是"成功"。

严格来说不改也能跑，但接口的语义清晰度是给别人（前端、第三方）看的，**状态码是契约的一部分**。

### async 判断题

| 题 | 答案 | 理由 |
|---|---|---|
| 1 读 JSON 文件 | `def` | 同步 `open`，交给线程池即可 |
| 2 `AsyncOpenAI` | **`async def` + `await`** | 库本身就是异步的，等待时让出线程 |
| 3 `requests` | `def` | `requests` 是同步阻塞库，写成 `async def` 会卡死整个服务 |
| 4 字符串比较 | `def` | 纯 CPU 计算，没有等待，`async` 毫无意义 |
| 5 `sqlite3` | `def` | 标准库 `sqlite3` 是同步的 |

第 3 题是最容易踩的坑：**只有第 2 题该写 `async def`**。`async def` 里出现 `requests`、`time.sleep`、同步 DB 驱动，会让所有请求一起等。
