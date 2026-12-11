# Day 5 验收清单

> 配套 `DAY1.md` / `DAY2.md` / `DAY3.md` / `DAY4.md` 使用。  
> 每完成一项就打勾。**打不了勾的，不要往下走。**
>
> 开工前先做两件事：
> 1. `cd D:\fastapi-day1`
> 2. `git status` —— 必须是 `working tree clean` 再动手（今晚已经推到 GitHub 了，起点干净）

---

## 进度总览

> 这份是**候选清单**，不是全都要做。按价值排序，A 做完就算 Day 5 达标，B–E 是加分项。

| 模块 | 目标 | 预计 | 状态 |
| -- | -- | -- | -- |
| A ⭐ | `POST /ai/puzzle`：AI 出完整谜题并自动存库 | 2.5 h | ✅ 已完成 |
| B | 收藏列表带上谜题内容（学 `joinedload`，治 N+1） | 1 h | ☐ |
| C | Docker + 部署上线（别人能用网址访问） | 2 h | ✅ 已完成（改用 Cloudflare 隧道） |
| D | pytest 正式测试（手写脚本 → 40 个用例） | 2 h | ☐ |
| E | 前端页面（一个能玩的最小页面） | 3 h | ✅ 已完成 |

**今天的主题是「从能用，到像个完整产品」。**

Day 1–3 解决"能不能用"，Day 4 解决"数据是谁的、别人能不能跑起来"。Day 5 解决的是**"这个东西能不能自己长出新内容"**——AI 出谜题一接上，你的项目就从"一个写死 5 条数据的 demo"变成"一个能源源不断产谜题的应用"。这是整条线里最有产品感的一步，也是 Day 2 就欠着的账。

---

## 开工前：五分钟盘点

**你现在有什么**（Day 4 结束 + Git 已推送）：

```
main.py              挂载 4 个 router：ai / auth / favorites / puzzles
db.py                engine / SessionLocal / Base / get_db
db_models.py         3 张表：Puzzle(8列) / Favorite(4列) / User(4列)
schemas.py           8 个 Pydantic 模型
routers/ai.py        /ai/ping   /ai/hint（已接 DeepSeek，能出一句提示）
routers/puzzles.py   GET列表 / GET count / GET {id} / POST 新建
routers/favorites.py POST / GET / DELETE（三个接口都过了 get_current_user）
routers/auth.py      注册 / 登录 / me
errors.py            统一错误格式 + 请求日志
puzzle.db            5 条谜题 + 2 个用户 + 1 条收藏
GitHub               https://github.com/123123-cmd-web/hanzi-riddle-box
```

**要解决的问题**：

| # | 问题 | 现象 | 今天在哪解决 |
| - | -- | -- | -- |
| 1 | 谜题靠手动塞 | 库里就 5 条，是 `seed.py` 写死的，用完了就没了 | 模块 A |
| 2 | 收藏列表是"哑巴" | `GET /favorites` 只返回 `puzzle_id`，前端拿到还得再查一次谜题内容 | 模块 B |
| 3 | 没有正式测试 | 12 个手写脚本能跑，但面试官更认 pytest | 模块 D |
| 4 | 别人只能看代码 | 没有网址能直接玩 | 模块 C / E |

第 1 条是今天的**主菜**，后面三条看你精力和兴趣挑。

---

# 模块 A ⭐：`POST /ai/puzzle`（今天的核心）

## A 要干嘛，一句话

> 前端传一个汉字 + 难度 → AI 编出一道完整谜题（谜面 + 提示）→ **自动存进数据库** → 返回这条谜题（带 id）。

跟现有的 `/ai/hint` 区别在哪：

| 接口 | 输入 | 输出 | 存库吗 |
| -- | -- | -- | -- |
| `/ai/hint`（已有） | 一个汉字 | 一句话提示 | ❌ 不存 |
| `/ai/puzzle`（今天做） | 一个汉字 + 难度 | 完整谜题（谜面/提示/难度/汉字） | ✅ 存进 puzzles 表 |

**关键点**：这是你的项目里第一个"AI 产生的数据会落库"的接口——AI 不再是玩具，而是内容生产线。写进简历时这句话很有分量。

---

## A 的四个小步骤

### ① 加请求/响应模型（`schemas.py`）

照着现有的 `HintRequest` / `HintResponse` 写，新增两个：

```python
class AIPuzzleRequest(BaseModel):
    word: str = Field(min_length=1, max_length=10, description="谜底汉字")
    difficulty: Literal["easy", "normal", "hard"] = Field(
        default="normal", description="难度"
    )


class AIPuzzleResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int                 # 存库后数据库给的编号，前端收藏要用
    word: str
    difficulty: str
    hint: str               # AI 编的谜面/提示语
    created_at: str
```

**注意**：`AIPuzzleResponse` 故意**不返回 `answer`**。谜底就是 `word`，返回出去等于把答案直接给玩家了。（`PuzzleResponse` 现在返回了 `answer`，这块语义有点乱，正好在 A 里理清楚——见下面"坑 3"。）

---

### ② 让 AI 输出结构化内容（`routers/ai.py`）

现在的 `/ai/hint` 是让 AI 吐一句纯文本。`/ai/puzzle` 要它吐**两样东西**（谜面 + 提示），纯文本不好解析，所以让它按 JSON 格式回答。

在 system prompt 里明确要求：

```
你是汉字谜语大师。根据我给的谜底和难度，编一道谜题。
只输出 JSON，格式：{"riddle": "谜面", "hint": "一句提示"}
不要 markdown 代码块，不要解释，不超过 100 字。
```

请求 DeepSeek 时加上 JSON 模式（DeepSeek 支持）：

```python
payload = {
    "model": "deepseek-chat",
    "messages": [...],
    "response_format": {"type": "json_object"},   # ← 强制 AI 输出合法 JSON
    "max_tokens": 200,
}
```

拿到返回后**必须校验**，别信 AI 的输出：

```python
data = resp.json()
content = data["choices"][0]["message"]["content"].strip()
parsed = json.loads(content)          # AI 偶尔会不听话，这里可能抛异常
riddle = parsed["riddle"]
hint = parsed["hint"]
```

> **说人话**：AI 是个很有才华但也偶尔犯迷糊的实习生。你让它交 JSON，它大多数时候会交，但偶尔塞个代码块标记、或者少个字段。所以拿到结果要"验货"，不能直接往数据库里塞。

**验收**：在 `/docs` 里调一次 `/ai/puzzle`，传 `{"word":"森","difficulty":"normal"}`，看 AI 能不能返回合法的谜面和提示。先别急着存库，确认 AI 这部分通了再说。

---

### ③ 存库（还是 `routers/ai.py`）

AI 的输出验货通过后，照抄 `routers/puzzles.py` 里 `create_puzzle` 的写法：

```python
now = datetime.now(timezone.utc).isoformat(timespec="seconds")
puzzle = Puzzle(
    word=req.word,
    difficulty=req.difficulty,
    hint_count=1,
    hint=hint,              # AI 编的提示
    answer=riddle,          # AI 编的谜面（见坑 3，字段语义要理清）
    created_at=now,
    updated_at=now,
)
db.add(puzzle)
db.commit()
db.refresh(puzzle)          # 拿到数据库分配的 id
return puzzle
```

需要注入数据库：`db: Session = Depends(get_db)`，跟其他路由一样。

**验收**：调一次接口 → 用 `GET /puzzles/count` 看总数是不是 +1 了 → 用 `GET /puzzles/{新id}` 看内容对不对。

---

### ④ 收尾：错误处理 + 验收脚本

**错误处理要覆盖这三种**（参考现有 `/ai/hint` 的写法）：

| 情况 | 返回码 | 提示 |
| -- | -- | -- |
| 没配 `DEEPSEEK_API_KEY` | 503 | 未配置 key |
| AI 超时 / 连不上 | 504 / 503 | AI 服务超时 |
| AI 返回的不是合法 JSON | 502 | AI 返回格式异常 |

**写一个验收脚本** `scripts/_test_ai_puzzle.py`（延续你的习惯）：

```python
# 至少测这 4 项：
# 1. 正常生成 → 201，返回带 id，库里条数 +1
# 2. word 传空 → 422（Pydantic 拦的）
# 3. 没配 key → 503（用 patch 模拟，别碰真实 .env）
# 4. AI 返回乱七八糟的东西 → 502（用 patch 模拟假响应）
```

跑法：`python -m scripts._test_ai_puzzle`。必须以退出码判断通过与否（Day 4 的教训：别只 grep Traceback）。

---

## A 的三个坑（提前告诉你，别踩）

**坑 1：AI 返回的 JSON 带 markdown 代码块**
有些模型会返回 ```` ```json {...} ``` ```` 这种。两种解法：一是 system prompt 里反复强调"不要代码块"，二是解析前先 `content.strip('`').replace('json','',1)` 洗一下。**推荐第一种 + `response_format`**，基本不会出现。

**坑 2：`/count` 路由的位置**
`GET /puzzles/count` 必须写在 `/puzzles/{puzzle_id}` 前面，否则 `count` 会被当成 id 去解析。你 Day 2 已经踩过一次了（`routers/puzzles.py` 第 39 行有注释提醒），新加路由时注意别把这个顺序弄乱。

**坑 3：`answer` 字段的语义**
现在 `Puzzle.answer` 在 `PuzzleRequest` 里的描述是"可选：自定义提示语"，但字段名又像"答案"。A 模块要存 AI 编的谜面，你得先决定：
- **方案一（推荐）**：`answer` 存谜面，`hint` 存提示，但 **`AIPuzzleResponse` 不返回 `answer`**（防剧透）；
- **方案二**：给 puzzles 表加一个 `riddle` 列（要写迁移脚本，参考 `MIGRATION-GUIDE.md`）。

两个都行，别纠结。**选方案一，今天不动表结构。**

---

## A 验收清单（全打勾才算完）

- ☐ `schemas.py` 加了 `AIPuzzleRequest` / `AIPuzzleResponse`
- ☐ `/ai/puzzle` 在 `/docs` 里出现，能传参调用
- ☐ 传一个汉字，AI 能返回合法谜面 + 提示
- ☐ 调用后 `GET /puzzles/count` 总数 +1
- ☐ 返回的谜题带 `id`，且能拿这个 id 去收藏
- ☐ 响应里**没有** `answer`（不剧透）
- ☐ 三种错误情况都返回了正确的状态码
- ☐ `scripts/_test_ai_puzzle.py` 按退出码判断，全过
- ☐ 提交一个 commit：`git add . && git commit -m "Day5: AI 出谜题并自动存库"`

---

# 模块 B：收藏列表带上谜题内容（加分项，1 h）

## B 要干嘛

现在的 `GET /favorites` 返回：

```json
[{"id": 1, "puzzle_id": 3, "created_at": "..."}]
```

前端想显示谜题内容，得拿 `puzzle_id=3` 再调一次 `GET /puzzles/3`。10 条收藏就是 11 次请求——这就是**N+1 查询问题**（1 次查列表 + N 次查详情）。

## B 怎么做（正好学 `joinedload`）

用 SQLAlchemy 的**关联加载**，一条 SQL 把收藏和谜题一起查出来：

```python
from sqlalchemy.orm import joinedload

stmt = (
    select(Favorite)
    .where(Favorite.user_id == current_user.id)
    .options(joinedload(Favorite.puzzle))     # ← 关键：一次性把谜题也查出来
    .order_by(Favorite.id.desc())
)
```

要让 `joinedload` 生效，`db_models.py` 里得补上表关系（现在只有 `ForeignKey`，没有 ORM 关系）：

```python
class Puzzle(Base):
    ...
    favorited_by: Mapped[list["Favorite"]] = relationship(back_populates="puzzle")

class Favorite(Base):
    ...
    puzzle: Mapped["Puzzle"] = relationship(back_populates="favorited_by")
```

然后 `FavoriteResponse` 里加一个嵌套字段：

```python
class FavoriteResponse(BaseModel):
    ...
    puzzle: PuzzleResponse       # 收藏记录里直接带谜题内容
```

**验收**：`GET /favorites` 一条请求就返回完整谜题内容，不用再二次查询。用日志中间件看请求耗时，应该比之前快。

> 这一步的意义：面试官问"你知道 N+1 吗"，你能说"我在收藏列表里遇到过，用 joinedload 解决的"——比背定义强一百倍。

---

# 模块 C / D / E（按兴趣挑，不强制）

## C：Docker + 部署上线（2 h）

让别人用一个网址就能访问你的项目。

- 写 `Dockerfile`：装 Python 3.12 → 复制代码 → `pip install -r requirements.txt` → `uvicorn main:app --host 0.0.0.0`
- 写 `.dockerignore`：把 `.env`、`puzzle.db`、`.venv` 排除掉（跟 `.gitignore` 一个道理）
- 本地先 `docker build` + `docker run` 验证能起来
- 部署到免费平台（Render / Railway / Fly.io 都有免费额度）

**注意**：上线前把 `.env` 里的 key 用平台的"环境变量"功能配进去，别把 key 写进代码或镜像。

## D：pytest 正式测试（2 h）

把 12 个手写脚本变成规范的 pytest 用例。

- 装 `pytest` + `httpx`（测试客户端用 `TestClient`）
- `tests/` 目录，按模块分文件：`test_auth.py` / `test_puzzles.py` / `test_favorites.py`
- 用 fixture 造一个内存数据库（`sqlite:///:memory:`），每个测试互不干扰
- 目标 40 个用例，覆盖正常流程 + 边界 + 错误码

**验收**：`pytest -q` 全绿，输出 `40 passed`。写进简历比"手写了 12 个脚本"专业得多。

## E：前端页面（3 h）

一个能玩的最小页面，不用 React 那么重。

- 一个 `index.html` + 一点原生 JS，直接调你的 API
- 三个功能：出谜题（调 `/ai/puzzle`）、看提示（调 `/ai/hint`）、收藏（调 `/favorites`）
- 用 FastAPI 的 `StaticFiles` 把页面挂到 `/` 上

**验收**：浏览器打开就能玩，输入一个汉字，AI 出谜题，点提示，能收藏。

### ✅ 实际完成（2026-12-11）

动手时发现原计划有个漏洞，改了方案：

| 原计划 | 实际做法 | 为什么改 |
| -- | -- | -- |
| 出谜题调 `/ai/puzzle` | 随机题调 `/play/puzzle`；AI 题调 `/ai/puzzle` 拿 id，再调 `/play/puzzle/{id}` 拿谜面 | `/ai/puzzle` 的响应里压根没有谜面（`answer`/`word` 语义反了），而 `/puzzles` 会把谜底一起返回 |
| 看提示调 `/ai/hint` | 直接用库里存的 `hint` 字段 | 提示早就存在数据库里了，没必要每次再花一次 AI 调用（还慢 3–10 秒） |
| 收藏调 `/favorites` | **没做** | 收藏要求登录，页面得先有登录态。留到以后 |

产出四个文件：

- `routers/play.py` —— `GET /play/puzzle`（随机出题）、`GET /play/puzzle/{id}`（按 id 取）、`POST /play/guess`（判对错）
- `static/index.html` —— 单文件页面，原生 JS，无框架无构建
- `scripts/_test_play.py` —— 8 组共 26 项检查
- `scripts/_fix_riddles.py` —— 给历史 5 条只有提示没有谜面的数据补谜面

**关键设计：双视角隔离。** `/puzzles` 是管理视角（能看到谜底 `word`），`/play` 是玩家视角（只给谜面 `riddle`）。谜底比对在服务端 `POST /play/guess` 里做，前端从头到尾拿不到答案——这才是"猜谜"该有的样子。

**顺手修的三个真 bug**：

1. `init_db` 种数据时 `answer=None`，新环境建库后一道题都出不来 → 改成带谜面的 3 条
2. `static/index.html` 里 `.ai-box{display:flex}` 压过了 `hidden` 属性的 `display:none`，导致 AI 输入框一直露在外面 → 补 `.ai-box[hidden]{display:none}`
3. 另一个：`tests/_test_delivery.py` 从来没有 `sys.exit`，以前"通过"其实只是"没抛异常" → 补上退出码判断

---

# 明确不做（今天别贪多）

- ❌ **刷新令牌 / token 黑名单** —— 24 小时够用
- ❌ **Alembic 迁移** —— 今天不动表结构，B 模块加关系不用迁移
- ❌ **用户头像 / 个人资料** —— 跟主线无关
- ❌ **支付 / 会员** —— 别想
- ❌ **Redis 缓存 / 消息队列** —— 现在数据量太小，加了反而是负担

**五个"不做"比五个"要做"更重要。** Day 5 最容易犯的错就是看到候选清单想全做，结果每个都做一半。

---

# 卡住了怎么办

1. **AI 返回解析不了** → 先把 AI 的原始返回 `print` 出来看看到底吐了什么，八成是 markdown 代码块或者多了一句话
2. **接口在 /docs 里不出现** → 检查 `main.py` 里 `app.include_router(ai.router)` 有没有加
3. **存库报字段错误** → 打印 `Puzzle.__table__.columns.keys()` 看真实列名
4. **改完不生效** → uvicorn 用了 `--reload` 吗？没有的话重启服务（PyCharm 里 `Ctrl+F2`）
5. **git push 又失败** → 记得带 `-c http.sslVerify=false`，而且樱花猫（SakuraCat）要开着。详见下面的"推送备忘"

---

# 附：Git 推送备忘（今晚踩坑总结）

代码已经在 GitHub 上了：**https://github.com/123123-cmd-web/hanzi-riddle-box**

**以后每次推送**：

```powershell
git -c http.sslVerify=false push
```

原因：樱花猫代理端口是 `127.0.0.1:12450`（已配成全局 proxy），它会替换 HTTPS 证书，Git 默认不认，所以单次关掉证书校验。

**如果换了网络或关了樱花猫**：先撤掉代理配置，否则 git 会走死路：

```powershell
git config --global --unset http.proxy
git config --global --unset https.proxy
```

要重新用代理推送时再加回来：

```powershell
git config --global http.proxy http://127.0.0.1:12450
git config --global https.proxy http://127.0.0.1:12450
```

---

## 最后一句

模块 A 做完，你的项目就毕业了——**从"背出来的 demo"变成"能自己长内容的 product"**。这句话可以直接写进简历的项目亮点里。

先做 A，做完来找我验收。B–E 看你当天状态再挑。
