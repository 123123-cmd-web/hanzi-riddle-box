# Day 4 验收清单

> 配套 `DAY1.md` / `DAY2.md` / `DAY3.md` 使用。  
> 每完成一项就打勾。**打不了勾的，不要往下走。**



---

## 进度总览

| 模块 | 目标                                  | 预计    | 状态 |
| -- | ----------------------------------- | ----- | -- |
| 热身 | 让项目能被别人跑起来（`.env` / `.env.example`） | 0.5 h | ☐  |
| A  | 用户注册登录（bcrypt + JWT）                | 3 h   | ☐  |
| B  | 收藏归个人所有（表结构变更 + 越权防护）               | 2 h   | ☐  |
| C  | 统一错误格式 + 请求日志 + README              | 2 h   | ☐  |

**今天的主题是「从能跑，到像个产品」。**

Day 1–3 解决的是"能不能用"，今天解决的是"这个数据是谁的"和"别人能不能跑起来"。这三件事缺一个，项目就写不进简历。

---

## 开工前：五分钟盘点

**你现在有什么**（Day 3 结束时）：

```
main.py            25 行    建 app + 挂 3 个 router
db.py              26 行    engine / SessionLocal / Base / get_db
db_models.py       28 行    Puzzle(8列) / Favorite(4列)
schemas.py         62 行    6 个 Pydantic 模型
routers/ai.py               /ai/ping  /ai/hint
routers/favorites.py        GET/POST /favorites  DELETE /favorites/{id}
routers/puzzles.py          谜题 4 个接口
puzzle.db                   5 条谜题 + 1 条收藏
```

**三个今天要解决的问题**：

| # | 问题            | 现象                         | 今天在哪解决    |
| - | ------------- | -------------------------- | --------- |
| 1 | 数据不分人         | 任何人不登录都能看到、删掉所有收藏          | 模块 A + B  |
| 2 | 密码没地方存        | 想让收藏"归个人"，就得先有"人"          | 模块 A      |
| 3 | 别人 clone 跑不起来 | `.env` 是空的、README 没有、依赖没固化 | 热身 + 模块 C |

第 3 条最容易拖，但它是简历项目的硬门槛。**面试官 clone 你的仓库跑不通，前面三天全白费。**

---

## 热身：15 分钟，把 key 搬进 `.env`

现在你的 `DEEPSEEK_API_KEY` 在 Windows 系统环境变量里（`HKLM`），本机能跑，**别人电脑上必然 503**。

### 做三步

**① 在项目根目录建 `.env`**（`.gitignore` 第 9 行已经挡住了，不会被提交）：

```
DEEPSEEK_API_KEY=sk-你的真实key
```

key 从哪拿：`Win + R` → `sysdm.cpl` → 高级 → 环境变量 → 下半部分"系统变量"里找 `DEEPSEEK_API_KEY`。

**② 建 `.env.example`**（这个要提交，是给别人看的模板）：

```
# 复制这个文件为 .env，然后填入你自己的 key
# 获取地址：https://platform.deepseek.com/api_keys
DEEPSEEK_API_KEY=sk-your-key-here
```

**③ 改 `routers/ai.py`，把 `load_dotenv()` 挪到读变量之前**（如果你还没写，就注意顺序）：

```python
from dotenv import load_dotenv
load_dotenv()                                    # 必须先执行
DEEPSEEK_API_KEY = os.getenv("DEEPSEEK_API_KEY", "")
```

### 顺带加一个 JWT 密钥

模块 A 要用，现在就一起写进 `.env`：

```
DEEPSEEK_API_KEY=sk-你的真实key
JWT_SECRET=换成你自己的随机字符串，越长越好，比如 32 位以上
```

`.env.example` 里对应加一行 `JWT_SECRET=change-me-to-a-random-string`。

> ⚠️ 这个密钥**一旦泄露就等于任何人都能伪造登录**。绝不能提交到 git，也绝不能硬编码在 `.py` 文件里。这是简历项目里最容易被面试官挑的一处。

### 验收

- [ ] `ls -a` 能看到 `.env` 和 `.env.example`
- [ ] `git check-ignore .env` 有输出（说明被忽略）
- [ ] `git check-ignore .env.example` **没有输出**（说明它会被提交）
- [ ] 重启 uvicorn 后 `/ai/hint` 依然 200

---

## 模块 A：用户注册登录

### 先搞清三件事的关系

很多人卡在这里，是因为没分清这三样东西：

| 东西          | 是什么            | 存哪                          | 谁看得见     |
| ----------- | -------------- | --------------------------- | -------- |
| **密码**      | 用户注册时输入的原始字符串  | **哪儿都不存**                   | 只有用户自己记得 |
| **哈希**      | 密码经过单向运算后的乱码   | 数据库 `users.hashed_password` | 数据库      |
| **令牌（JWT）** | 登录成功后发的"临时通行证" | 前端存起来，每次请求带上                | 前端       |

**关键：数据库里永远不存密码原文。** 哈希是单向的——能算出哈希，但没法从哈希倒推回密码。所以即使数据库被拖走，攻击者也拿不到用户的密码。

### 为什么不用 passlib

FastAPI 官方教程用 `passlib[bcrypt]`，但 **`passlib` 1.7.4 和 `bcrypt` 4.x 不兼容**，会报：

```
AttributeError: module 'bcrypt' has no attribute '__about__'
```

这个报错会让你查半小时，然后发现是版本问题。**直接用 `bcrypt` 库本身，别用 passlib 包一层。**

### 装依赖

你的 venv 是 `uv` 建的，没有 `pip`，所以用这条：

```bash
uv pip install --python .venv/Scripts/python.exe pyjwt bcrypt python-multipart
```

三个包各自的用途：

| 包                  | 干什么                                                           |
| ------------------ | ------------------------------------------------------------- |
| `pyjwt`            | 生成和验证 JWT                                                     |
| `bcrypt`           | 密码哈希                                                          |
| `python-multipart` | **登录接口用表单提交时必需**，缺了会报 `Form data requires "python-multipart"` |

装完确认：

```bash
python -c "import jwt, bcrypt, multipart; print(jwt.__version__, bcrypt.__version__)"
```

---

### 第一步：加 `User` 模型

在 `db_models.py` 末尾追加：

```python
class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    username: Mapped[str] = mapped_column(String(20), unique=True, index=True)
    hashed_password: Mapped[str] = mapped_column(String(128))
    created_at: Mapped[str]
    updated_at: Mapped[str]
```

`unique=True` 让用户名不能重复，`index=True` 让它查得快（登录时每次都要按用户名查）。**这两个都不是可选项**——不加 `unique`，你能注册两个同名用户，登录时查出来是谁全看运气。

### 第二步：建新表

不用删库。在项目根跑：

```bash
python -c "from db import Base, engine; import db_models; Base.metadata.create_all(engine)"
```

`create_all` 只建**不存在的**表，已有的 `puzzles`、`favorites` 原样不动。验证：

```bash
python -c "import sqlite3; c=sqlite3.connect('puzzle.db'); print([r[0] for r in c.execute(\"SELECT name FROM sqlite_master WHERE type='table'\")])"
```

应该看到 `users` 出现在列表里。

### 第三步：加 schema

`schemas.py` 末尾追加：

```python
class UserRegister(BaseModel):
    """注册请求体。"""
    username: str = Field(min_length=3, max_length=20, description="用户名 3-20 位")
    password: str = Field(min_length=6, max_length=64, description="密码至少 6 位")


class UserResponse(BaseModel):
    """返回给前端的用户信息。注意：没有 hashed_password。"""
    model_config = ConfigDict(from_attributes=True)
    id: int
    username: str
    created_at: str


class Token(BaseModel):
    """登录成功后返回的令牌。"""
    access_token: str
    token_type: str = "bearer"
```

**`UserResponse` 故意不包含 `hashed_password`。** 这是三道门的老规矩：不该出去的东西，门口就别写。你要是图省事直接 `return user`，哈希会原样吐给前端。

### 第四步：建 `routers/auth.py`

```python
"""注册与登录。整个项目只有这个文件管"你是谁"。"""

from datetime import datetime, timedelta, timezone

import bcrypt
import jwt
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from sqlalchemy import select
from sqlalchemy.orm import Session

from db import get_db
from db_models import User
from schemas import Token, UserRegister, UserResponse

router = APIRouter(prefix="/auth", tags=["认证"])

# tokenUrl 指向登录接口。/docs 右上角的 Authorize 按钮就靠它
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/login")


def _secret() -> str:
    import os
    key = os.getenv("JWT_SECRET", "")
    if not key:
        raise RuntimeError("未配置 JWT_SECRET，请检查 .env")
    return key


def hash_password(password: str) -> str:
    """把明文密码变成不可逆的哈希字符串。"""
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def verify_password(password: str, hashed: str) -> bool:
    """校验：把用户这次输入的密码用同样的规则算一遍，比对哈希。"""
    return bcrypt.checkpw(password.encode("utf-8"), hashed.encode("utf-8"))


def create_access_token(user_id: int) -> str:
    payload = {
        "sub": str(user_id),            # 注意：必须是字符串
        "exp": datetime.now(timezone.utc) + timedelta(hours=24),
    }
    return jwt.encode(payload, _secret(), algorithm="HS256")


@router.post("/register", response_model=UserResponse, status_code=201)
def register(req: UserRegister, db: Session = Depends(get_db)):
    exists = db.scalar(select(User).where(User.username == req.username))
    if exists is not None:
        raise HTTPException(status_code=409, detail=f"用户名 {req.username} 已被占用")

    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    user = User(
        username=req.username,
        hashed_password=hash_password(req.password),
        created_at=now,
        updated_at=now,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


@router.post("/login", response_model=Token)
def login(form: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)):
    user = db.scalar(select(User).where(User.username == form.username))
    # ⚠️ 用户不存在和密码错，必须返回同一句话，否则等于告诉别人"这个用户名存在"
    if user is None or not verify_password(form.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="用户名或密码错误",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return Token(access_token=create_access_token(user.id))


@router.get("/me", response_model=UserResponse)
def read_me(current: User = Depends(get_current_user)):
    return current


def get_current_user(
    token: str = Depends(oauth2_scheme),
    db: Session = Depends(get_db),
) -> User:
    """从 Authorization 头里解出用户。任何受保护接口都可以 Depends 它。"""
    credentials_error = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="登录已失效，请重新登录",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = jwt.decode(token, _secret(), algorithms=["HS256"])
        user_id = int(payload.get("sub", 0))
    except (jwt.PyJWTError, ValueError):
        raise credentials_error

    user = db.get(User, user_id)
    if user is None:
        raise credentials_error
    return user
```

### 五个必须弄懂的点

**① `sub` 为什么必须是字符串**

PyJWT 2.10+ 强制要求 `sub` 是 string，传 `int` 会报：

```
InvalidSubjectError: Subject must be a string
```

所以 `str(user_id)` 存、`int(...)` 取回来。

**② 为什么登录用 `OAuth2PasswordRequestForm` 而不是 JSON**

这是 OAuth2 标准。代价是登录接口要收 **form-data** 而不是 JSON：

```
POST /auth/login
Content-Type: application/x-www-form-urlencoded

username=alice&password=123456
```

好处是 **`/docs` 右上角会出现一个 Authorize 按钮**，点进去输账号密码，之后所有受保护接口自动带 token，不用手动复制。这个体验在演示时非常加分。

⚠️ 这就是为什么必须装 `python-multipart`。不装，接口直接 500。

**③ 用户不存在和密码错，为什么返回同一句**

如果用户不存在返回"用户不存在"、密码错返回"密码错误"，等于送了一个探测工具：攻击者能逐个试出哪些用户名已注册。**安全上这叫用户枚举漏洞。**

**④ `bcrypt.checkpw` 的第二个参数是 `bytes`**

传字符串会报 `TypeError: Strings must be encoded before hashing`。注意 `hashed.encode("utf-8")`。

**⑤ `get_current_user` 写在 `read_me` 后面，但能直接用**

Python 在**函数被调用时**才去找 `get_current_user` 这个名字，而 `read_me` 只有在请求进来时才被调用。所以定义顺序反了也能跑。

但这只是"能跑"，可读性差。**建议把它挪到文件前半部分**，按"工具函数 → 路由"的顺序组织。

### 挂上 router

`main.py` 加两行：

```python
from routers import ai, auth, favorites, puzzles
...
app.include_router(auth.router)
```

### 验收标准

**A1 注册**

- [ ] `POST /auth/register`，body `{"username":"alice","password":"123456"}` → **201**
- [ ] 返回里**没有** `hashed_password`，只有 `id` / `username` / `created_at`
- [ ] 数据库里 `hashed_password` 是一串 `$2b$12$...` 开头的乱码，**不是** `123456`

**A2 用户名唯一**

- [ ] 用同一个 `username` 再注册一次 → **409**，"用户名 alice 已被占用"

**A3 登录**

- [ ] `POST /auth/login`，form 里填 `username=alice&password=123456` → 200
- [ ] 返回 `{"access_token":"eyJ...","token_type":"bearer"}`
- [ ] 密码填错 → **401**，"用户名或密码错误"
- [ ] 用户名不存在 → **401**，**同一句话**

**A4 带 token 访问受保护接口**

- [ ] `GET /auth/me`，不带 `Authorization` 头 → **401**
- [ ] 带上 `Authorization: Bearer <token>` → **200**，返回 `{"id":1,"username":"alice"}`
- [ ] token 乱改一个字符 → **401**

**A5 `/docs` 有登录按钮**

- [ ] 打开 `/docs`，右上角出现 **Authorize** 锁形按钮
- [ ] 点进去填 alice / 123456 → 之后 `/auth/me` 点 Try it out 能直接调通

> A5 是今天最有成就感的一条。它证明你写的不是"内部脚本"，而是标准认证。

---

## 模块 B：收藏归个人所有

### 先看一个设计错误

你现在的 `favorites` 表：

```sql
CREATE TABLE favorites (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    puzzle_id INTEGER NOT NULL UNIQUE,      -- ← 问题在这
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    FOREIGN KEY (puzzle_id) REFERENCES puzzles (id)
)
```


`puzzle_id ... UNIQUE` 的意思是"**整个表里这一列不许重复**"。Day 3 这是对的——一个谜题只能被收藏一次。

**但有了用户之后，这句话就错了。** 正确的规则是：

> **每个用户，对每个谜题最多收藏一次。**

alice 和 bob 都应该能收藏"明"。而现在的约束会让 bob 收到 409，提示"已经被收藏过了"——他根本不知道是谁收的。

**这是数据库设计里最经典的一类错误：约束的粒度错了。** 从"全局唯一"变成"每人唯一"，就要动表结构。

### SQLite 改表为什么麻烦

其他数据库一句 `ALTER TABLE favorites ADD COLUMN user_id ...` 就行，但：

- **SQLite 支持 `ADD COLUMN`**，但加不了复合 `UNIQUE` 约束
- **SQLite 不支持删除、修改已有约束**

所以标准做法是**重建表**：建新表 → 搬数据 → 删旧表 → 改名。这个套路在真实项目里天天用，值得手写一遍。

### 第一步：写迁移脚本 `migrate_day4.py`

```python
"""Day 4 数据迁移：favorites 表加 user_id，唯一约束改成 (user_id, puzzle_id)。

跑法：python migrate_day4.py
注意：会先备份成 puzzle.db.bak，出问题可以拷回来。
"""

import shutil
import sqlite3

shutil.copy("puzzle.db", "puzzle.db.bak")
print("已备份到 puzzle.db.bak")

conn = sqlite3.connect("puzzle.db")
cur = conn.cursor()
cur.execute("PRAGMA foreign_keys = OFF")     # 重建表期间必须先关外键

# ① 新表：user_id + 复合唯一约束
cur.execute("""
    CREATE TABLE favorites_new (
        id          INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id     INTEGER NOT NULL,
        puzzle_id   INTEGER NOT NULL,
        created_at  TEXT    NOT NULL,
        updated_at  TEXT    NOT NULL,
        FOREIGN KEY (user_id)   REFERENCES users(id),
        FOREIGN KEY (puzzle_id) REFERENCES puzzles(id),
        UNIQUE (user_id, puzzle_id)
    )
""")

# ② 搬数据。老收藏没有主人，统一归给 id 最小的用户
first_user = cur.execute("SELECT id FROM users ORDER BY id LIMIT 1").fetchone()
if first_user is None:
    print("还没有用户，收藏直接清空")
else:
    uid = first_user[0]
    cur.execute("""
        INSERT INTO favorites_new (id, user_id, puzzle_id, created_at, updated_at)
        SELECT id, ?, puzzle_id, created_at, updated_at FROM favorites
    """, (uid,))
    print(f"老收藏已归给用户 id={uid}")

# ③ 删旧表，新表改名
cur.execute("DROP TABLE favorites")
cur.execute("ALTER TABLE favorites_new RENAME TO favorites")

conn.commit()
cur.execute("PRAGMA foreign_keys = ON")
conn.close()
print("迁移完成")
```

### 三个细节

**① `PRAGMA foreign_keys = OFF` 必须在重建前执行**

不关的话，`DROP TABLE favorites` 会因外键引用报错；更糟的是 SQLite 在重建过程中可能**静默丢掉外键定义**。

**② `INSERT ... SELECT` 是搬数据的最短写法**

不用把数据读到 Python 再插回去，一条 SQL 就够。`(id, ?, puzzle_id, ...)` 里那个 `?` 就是你算出来的 `uid`。

**③ 老数据的归属必须做决定**

"没有主人的收藏"是不存在的状态。要么归给第一个用户，要么全清空。**现实项目里这一步必须问产品经理**——这里面涉及真实用户数据，不能自己拍脑袋。你现在选哪个都行，但要知道这是个决策。

### 第二步：改 ORM 模型

`db_models.py` 里 `Favorite` 整块替换：

```python
class Favorite(Base):
    __tablename__ = "favorites"
    __table_args__ = (
        UniqueConstraint("user_id", "puzzle_id", name="uq_favorite_user_puzzle"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    puzzle_id: Mapped[int] = mapped_column(ForeignKey("puzzles.id"))
    created_at: Mapped[str]
    updated_at: Mapped[str]
```

顶部 import 补：

```python
from sqlalchemy import ForeignKey, String, UniqueConstraint
```

**注意 `puzzle_id` 上的 `unique=True` 必须删掉。** 留着就变成"复合唯一 + 单列唯一"，第二个用户还是收藏不了。

`user_id` 上的 `index=True` 是给"查我的收藏"提速的。收藏量一大，没索引的查询会全表扫。

### 第三步：改 `routers/favorites.py`

四个接口全部加上 `current: User = Depends(get_current_user)`：

```python
from routers.auth import get_current_user


@router.get("", response_model=list[FavoriteResponse])
def list_favorites(
    current: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    stmt = (
        select(Favorite)
        .where(Favorite.user_id == current.id)      # ← 只看自己的
        .order_by(Favorite.id.desc())
    )
    return list(db.scalars(stmt).all())


@router.post("", response_model=FavoriteResponse, status_code=201)
def create_favorite(
    req: FavoriteRequest,
    current: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ensure_puzzle_exists(req.puzzle_id, db)

    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    fav = Favorite(
        user_id=current.id,                          # ← 谁收藏的
        puzzle_id=req.puzzle_id,
        created_at=now,
        updated_at=now,
    )
    try:
        db.add(fav)
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail=f"你已经收藏过谜题{req.puzzle_id}")
    db.refresh(fav)
    return fav
```

删除接口最需要注意——**不能只按 id 删，必须同时校验归属**：

```python
@router.delete("/{fav_id}", status_code=204)
def delete_favorite(
    fav_id: int,
    current: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    fav = db.scalar(
        select(Favorite).where(
            Favorite.id == fav_id,
            Favorite.user_id == current.id,     # ← 关键
        )
    )
    if fav is None:
        # 别人的收藏，一律当"不存在"，不要返回 403
        raise HTTPException(status_code=404, detail=f"收藏{fav_id}不存在")
    db.delete(fav)
    db.commit()
```

**这里原来的 `get_favorite_or_404` 依赖就废了**，因为它只按 id 查，不管是谁的。直接写进函数里更清楚。记得把它删掉，不然会留下一个"看起来能用、其实是越权入口"的函数。

### 为什么越权要返回 404 而不是 403

403 的意思是"这个东西存在，但你没权限"——**等于确认了这条记录存在**。攻击者可以靠 403/404 的差别，一个个试出别人有多少条收藏。

返回 404（"就是没有"）什么都不泄露。**这是安全设计里的默认选择：宁可让攻击者困惑，不要给他任何信息。**

### 验收标准

**B1 表结构变了**

- [ ] `PRAGMA table_info(favorites)` 能看到 `user_id` 列
- [ ] `PRAGMA index_list(favorites)` 能看到 `sqlite_autoindex_favorites_*`（复合唯一约束的索引）
- [ ] 旧的那个 `puzzle_id` 单列唯一索引**不见了**

**B2 两个人能收藏同一个谜题**

- [ ] alice 登录，收藏谜题 1 → **201**
- [ ] 注册 bob，登录，收藏谜题 1 → **201**（**不再是 409**）
- [ ] alice 再收藏谜题 1 → **409**，"你已经收藏过谜题1"

> 这三条是模块 B 的核心。第二条过了，说明约束粒度改对了。

**B3 各看各的**

- [ ] alice 的 `GET /favorites` 只返回自己的
- [ ] bob 的 `GET /favorites` 只返回自己的
- [ ] 两个列表里没有对方的记录

**B4 不能删别人的**

- [ ] alice 收藏后拿到 `fav_id`
- [ ] bob 用自己的 token 删这个 `fav_id` → **404**（不是 204，也不是 403）
- [ ] alice 再查列表，记录**还在**

> B4 是安全验收。这一条过了，才能说自己写过"有权限控制"的接口。

**B5 不带 token 一律拒绝**

- [ ] 不登录直接 `GET /favorites` → **401**
- [ ] 不登录直接 `POST /favorites` → **401**

---

## 模块 C：统一错误格式 + 请求日志 + 交付化

### 先看现在的问题

同样是出错，你的项目现在返回三种形状：

```json
{"detail": "谜题999不存在"}                                    // 自己 raise 的
{"detail": [{"type":"missing","loc":["body","word"], ...}]}   // Pydantic 422
{"Internal Server Error"}                                      // 未捕获异常的纯文本
```

前端要写三套解析逻辑。**这是"能用"和"产品"的差距。**

### 第一步：统一错误格式

新建 `errors.py`：

```python
"""全局异常处理。让所有错误都长成同一个形状。"""

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException


def register_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(StarletteHTTPException)
    async def http_error(request: Request, exc: StarletteHTTPException):
        return JSONResponse(
            status_code=exc.status_code,
            content={"code": exc.status_code, "message": str(exc.detail)},
        )

    @app.exception_handler(RequestValidationError)
    async def validation_error(request: Request, exc: RequestValidationError):
        # 422 的原始 detail 是一大坨，挑出第一条给人看
        first = exc.errors()[0] if exc.errors() else {}
        field = ".".join(str(x) for x in first.get("loc", [])[1:]) or "请求体"
        return JSONResponse(
            status_code=422,
            content={
                "code": 422,
                "message": f"{field}: {first.get('msg', '参数有误')}",
                "detail": exc.errors(),
            },
        )

    @app.exception_handler(Exception)
    async def unhandled(request: Request, exc: Exception):
        # 绝对不要把 str(exc) 返回给前端——里面可能有 SQL、文件路径、密钥
        return JSONResponse(
            status_code=500,
            content={"code": 500, "message": "服务器内部错误，请稍后重试"},
        )
```

`main.py` 里挂一行：

```python
from errors import register_error_handlers
register_error_handlers(app)
```

**三个要点：**

- **要捕获 `StarletteHTTPException`，不是 FastAPI 的 `HTTPException`。** FastAPI 的那个是它的子类，但 404（路径不存在）是 Starlette 抛的，只捕获子类会漏掉。
- **500 的错误信息绝不能原样返回。** `str(exc)` 里可能有数据库连接串、文件路径。日志里记全，返回给用户只给一句话。
- **`detail` 字段保留给 422。** 前端做表单逐字段提示时需要它，其他错误不需要。

### 第二步：请求日志中间件

同一个文件里加：

```python
import logging
import time

logger = logging.getLogger("puzzlebox")


def register_middleware(app: FastAPI) -> None:
    @app.middleware("http")
    async def log_requests(request: Request, call_next):
        start = time.perf_counter()
        response = await call_next(request)
        cost_ms = (time.perf_counter() - start) * 1000
        logger.info(
            "%s %s -> %s  %.1fms",
            request.method, request.url.path, response.status_code, cost_ms,
        )
        return response
```

`main.py` 里：

```python
from errors import register_error_handlers, register_middleware
register_error_handlers(app)
register_middleware(app)
```

跑起来之后，uvicorn 窗口每来一个请求就多一行：

```
INFO:     puzzlebox: GET /puzzles -> 200  12.3ms
```

**这行日志的价值**：以后接口慢，你能一眼看出慢在哪个请求、慢了多少。`/ai/hint` 那 2 秒会明显跳出来。

**注意 `call_next` 前后各取一次时间**，而不是在函数开头和结尾——因为中间件是"包住"请求的，`start` 在请求处理前，`cost_ms` 在响应生成后。

### 第三步：交付化

**① 补全 `requirements.txt`**

现在的只写了 5 个，`sqlalchemy` 都没在里面。完整版：

```
fastapi==0.165.0
uvicorn[standard]==0.54.0
pydantic==2.14.4
sqlalchemy==2.1.9
httpx==0.29.0
python-dotenv==1.2.4
pyjwt==2.15.1
bcrypt==5.1.0
python-multipart==0.0.34
```

版本号用你实际装的那个。查版本：

```bash
python -c "import jwt, bcrypt; print(jwt.__version__, bcrypt.__version__)"
```

**② 写 `README.md`**

最少要有这四块：

```markdown
# 汉字谜盒

一个用 FastAPI 写的汉字谜题后端，支持 AI 出提示。

## 技术栈
FastAPI 0.165 · SQLAlchemy 2.1 · SQLite · Pydantic v2 · DeepSeek API

## 本地启动
git clone ...
cd fastapi-day1
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env        # 然后填入你的 key
uvicorn main:app --reload

打开 http://127.0.0.1:8000/docs

## 接口一览
| 方法 | 路径 | 需要登录 | 说明 |
|---|---|---|---|
| POST | /puzzles | 否 | 新建谜题 |
| GET | /puzzles | 否 | 谜题列表 |
| GET | /puzzles/{id} | 否 | 谜题详情 |
| GET | /puzzles/count | 否 | 总数 |
| POST | /auth/register | 否 | 注册 |
| POST | /auth/login | 否 | 登录，拿 token |
| GET | /auth/me | 是 | 当前用户 |
| GET | /favorites | 是 | 我的收藏 |
| POST | /favorites | 是 | 收藏谜题 |
| DELETE | /favorites/{id} | 是 | 取消收藏 |
| POST | /ai/hint | 否 | AI 生成提示 |

## 项目结构
（把 tree 贴进去）
```

**③ 首页加一句说明**

`GET /` 现在返回 `{"message":"Hello FastAPI"}`——面试官点进来看到这句会觉得这是教程作业。改成：

```python
@app.get("/")
def read_root():
    return {
        "name": "汉字谜盒 API",
        "version": "0.4.0",
        "docs": "/docs",
        "endpoints": {"puzzles": "/puzzles", "auth": "/auth/register", "ai": "/ai/hint"},
    }
```


### 验收标准

**C1 错误格式统一**

- [ ] `GET /puzzles/999` → `{"code":404,"message":"谜题999不存在"}`
- [ ] `POST /puzzles` 传空 body → 422，`message` 是 `word: Field required` 这类人能读懂的话
- [ ] `GET /puzzles/abc` → 422，而不是 500
- [ ] 三种错误**都是 `code` + `message` 两个字段**

**C2 日志有耗时**

- [ ] 每来一个请求，uvicorn 窗口多一行带 `ms` 的日志
- [ ] `/ai/hint` 那行的耗时时长明显大于 `/puzzles/count`

**C3 requirements 能装**

- [ ] `pip install -r requirements.txt` 在干净环境能跑通（至少没有包名拼错）
- [ ] `sqlalchemy`、`pyjwt`、`bcrypt`、`python-multipart` 都在里面

**C4 README 能让别人跑起来**

- [ ] README 里的启动命令，你自己照着做一遍能成功
- [ ] 把 `.env` 临时改名（模拟"别人没有 key"），`/ai/hint` 返回 **503 + 中文提示**，不是 500

> C4 第二条是这次热身的最终验证：**别人没有你的系统环境变量，也能得到一句看得懂的提示。**

---

## 今天不做

明确划掉，别贪：

- ❌ **Alembic 迁移** —— 手写一次 `migrate_day4.py` 就够理解原理了，工具留到有正式需求时再上
- ❌ **refresh token / token 黑名单** —— 24 小时过期够用，退出登录就是前端删掉 token
- ❌ **邮箱验证、找回密码** —— 需要发邮件服务，不是后端逻辑问题
- ❌ **角色权限（管理员）** —— 现在是"每个用户管自己的"，没有管理员概念
- ❌ **Docker / 部署到公网** —— 今天只做到"能交付"，上线留 Day 5
- ❌ **前端页面** —— `/docs` 依然是你的前端
- ❌ **pytest 正式测试** —— 手写断言脚本够用

**特别注意：不要为了"看起来专业"就去加 Alembic。** 一个能跑的手写迁移脚本 + 一句"我知道 Alembic 是干这个的"，比装一堆用不起来的工具更值得信任。

---

## 卡住了怎么办

| 现象 | 原因 |
| --- | --- |
| `Form data requires "python-multipart"` | 没装 `python-multipart`，或装到了别的 Python 里 |
| `AttributeError: module 'bcrypt' has no attribute '__about__'` | 用了 `passlib` + `bcrypt` 4.x。**删掉 passlib，直接用 bcrypt** |
| `InvalidSubjectError: Subject must be a string` | JWT 的 `sub` 传了 `int`，要 `str(user_id)` |
| `TypeError: Strings must be encoded` | `bcrypt.hashpw` 要 `bytes`，要用 `.encode("utf-8")` |
| 登录接口 422 | 用了 JSON body，但它要 **form-data** |
| `NOT NULL constraint failed: favorites.user_id` | 忘了给 `user_id` 赋值，或表没迁移 |
| 第二个用户收藏同一谜题还是 409 | 旧的 `puzzle_id UNIQUE` 单列约束还在，表没重建 |
| `UNIQUE constraint failed: favorites.puzzle_id` | 同上，去查 `sqlite_autoindex_favorites_1` 是否存在 |
| `RuntimeError: 未配置 JWT_SECRET` | `.env` 没写 `JWT_SECRET`，或 `load_dotenv()` 没执行 |
| 换个终端启动就 401 | 新终端读的 `.env` 位置不同，或者服务没重启 |
| 500 但看不到任何报错 | 全局异常处理器把信息吞了。**看 uvicorn 窗口的 traceback**，别只看接口返回 |
| `PRAGMA foreign_keys` 改完不生效 | SQLite 的这个开关是**连接级**的，不是数据库级的，每个连接都要重设 |

---

## 完成标志

今天真正做完的标准：

- [ ] 两个用户能各自收藏同一个谜题，互不干扰
- [ ] 不带 token 访问收藏接口一律 401
- [ ] 别人的 token 删不掉我的收藏（404）
- [ ] 三种错误（404 / 422 / 500）返回同一种 JSON 形状
- [ ] 每个请求在日志里有一行，带耗时
- [ ] `.env.example` 在仓库里、`.env` 被 git 忽略
- [ ] README 里的命令，你自己照着走一遍能跑通
- [ ] 能说清为什么数据库里不能存明文密码

八条都做到，这就是一个能写进简历的项目了。

---

## Day 5 预告

做完今天，剩下的都是"锦上添花"，按价值排序：

1. **`POST /ai/puzzle`** —— 给一个汉字，AI 出完整谜题并存库（Day 2 就欠着，最有产品感）
2. **收藏列表带上谜题内容** —— 现在 `GET /favorites` 只有一个 `puzzle_id`，前端还得再查一次。会有 N+1 查询问题，正好学 `joinedload`
3. **Docker + 部署上线** —— 让别人能用网址访问
4. **pytest 正式测试** —— 把现在手写的回归脚本变成 40 个测试用例
5. **前端页面** —— 一个能玩的最小页面

第 1 条和第 2 条加起来，这个项目就"完整"了；第 3 条决定它能写进简历的哪个位置。
