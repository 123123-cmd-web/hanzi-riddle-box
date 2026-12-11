# 方案 A：Render 免费部署（账本 + 步骤）

> 配套 `DAY5.md` 使用。这份文档解决一件事：**用 0 元把你的项目变成一个能点开的网址。**
>
> 先说清楚：免费是有代价的。这份文档把"代价"全部摊开写，你心里有数再动手。

---

## 一、账本：钱到底花在哪

### 1. 固定成本：0 元

| 项目 | 价格 | 说明 |
| -- | -- | -- |
| Render Web Service | **¥0** | 免费层：512MB 内存 / 0.1 CPU / 750 实例小时每月 |
| 子域名 `xxx.onrender.com` | **¥0** | 注册后自动分配 |
| HTTPS 证书 | **¥0** | 自动签发，不用管 |
| GitHub 仓库 | **¥0** | 你已经有了 |

**750 小时够不够？** 一个月 31 天 = 744 小时。免费服务 15 分钟没人访问就自动休眠（休眠不耗小时），所以实际远远用不完。**一个服务完全够。**

### 2. 变量成本：DeepSeek 调用费

你的 `/ai/puzzle` 和 `/ai/hint` 每调一次，DeepSeek 就收一次钱。

**一次调用大概烧多少？**

```
输入：system prompt ~150 token + 用户问题 ~50 token = 200 token
输出：AI 编的谜题 ~100 token
合计：约 300 token
```

按 DeepSeek 官方 2026 年调整后的高峰价（输入 9 元/百万 token、输出 27 元/百万 token）算：

```
200 ÷ 1,000,000 × 9  = 0.0018 元
100 ÷ 1,000,000 × 27 = 0.0027 元
合计 ≈ 0.0045 元 / 次  → 约半分钱
```

空闲时段（非工作日 9–12 点、14–18 点）**价格减半**。

**换成你能感知的说法：**

| 调用次数 | 成本 |
| -- | -- |
| 100 次 | ≈ ¥0.45 |
| 1,000 次 | ≈ ¥4.5 |
| 10,000 次 | ≈ ¥45 |

**所以：自己演示、面试官点几下，一个月花不到 1 块钱。**

### 3. 真正的风险（必须知道）

**风险一：链接公开后被恶意刷 AI 接口。**

如果有人写个脚本循环调你的 `/ai/puzzle` 一万次，你的 DeepSeek 余额就少了 45 块。免费层不限制请求次数，所以这个风险是真实存在的。

**对策（三选一）：**
- 简单版：链接别发到公开群，只贴给面试官/朋友
- 进阶版：给 `/ai/*` 加登录校验（`Depends(get_current_user)`），没登录不让调
- 彻底版：加个每日调用上限（比如每个用户每天 20 次）

**风险二：免费层没有持久磁盘，数据会丢。**

这是最容易被忽略的坑，下面第三节专门讲。

**风险三：国内访问慢，甚至打不开。**

`onrender.com` 在国内访问不稳定。面试官如果转圈圈，体验很差。这个没法用钱解决（除非换国内服务器），只能接受，或者在简历里注明"如打不开请开代理"。

---

## 二、部署前必须改的 3 处代码

**你现在这个项目，直接部署上去 100% 会报错。** 原因很简单：数据库是空的、表都没建。

### 改动 1：`main.py` 加"启动时自动建表 + 塞初始数据"

**为什么必须改**：Render 上的数据库是全新的空文件。你不建表，所有接口一调就 500（"no such table"）。

打开 `main.py`，在最上面加这些：

```python
from contextlib import asynccontextmanager
from datetime import datetime, timezone

from db import Base, engine, SessionLocal
from db_models import Puzzle
import db_models  # noqa: F401  这行必须留，否则 Base 不知道有哪些表
```

然后在 `app = FastAPI(...)` **之前**加两个函数：

```python
def init_db() -> None:
    """建表；如果库是空的，塞三条初始谜题。"""
    Base.metadata.create_all(engine)
    db = SessionLocal()
    try:
        if db.query(Puzzle).count() == 0:
            now = datetime.now(timezone.utc).isoformat(timespec="seconds")
            for word, diff in [("雨", "hard"), ("梦", "easy"), ("灯", "normal")]:
                db.add(Puzzle(
                    word=word, difficulty=diff, hint_count=1,
                    answer=None, hint=None,
                    created_at=now, updated_at=now,
                ))
            db.commit()
    finally:
        db.close()


@asynccontextmanager
async def lifespan(app):
    init_db()          # 服务启动时跑一次
    yield
```

最后把建 app 那行改成带 `lifespan`：

```python
app = FastAPI(title="汉字谜盒", version="0.4.0", lifespan=lifespan)
```

> **说人话**：`lifespan` 是 FastAPI 的"开机自检"钩子。服务一启动，它先把表建好、把初始数据塞进去，然后才开始接客。这样每次 Render 重启（数据被清空），它都会自动重建，不至于一片空白。

**本地验证**：改完 `python -m uvicorn main:app --reload`，看启动日志没报错、`GET /puzzles` 有 3 条数据，就对了。

---

### 改动 2：`requirements.txt` 加一行 `gunicorn`

Render 官方推荐用 gunicorn 跑 Python 服务（比裸 uvicorn 稳）。加在文件末尾：

```
gunicorn==23.0.0
```

> 其实直接用 uvicorn 也能跑，但 gunicorn 是生产环境的标准做法，加上不吃亏。

---

### 改动 3：新建 `render.yaml`（可选，但强烈建议）

在项目根目录建这个文件，Render 会按它自动配置，省得你在网页上一项项填：

```yaml
services:
  - type: web
    name: hanzi-riddle-box
    runtime: python
    plan: free
    buildCommand: pip install -r requirements.txt
    startCommand: gunicorn main:app -w 2 -k uvicorn.workers.UvicornWorker --bind 0.0.0.0:$PORT
    envVars:
      - key: DEEPSEEK_API_KEY
        sync: false          # 值在 Render 后台填，不写进文件
      - key: JWT_SECRET
        sync: false
      - key: JWT_EXPIRE_HOURS
        value: "24"
      - key: PYTHON_VERSION
        value: "3.12.15"
```

**注意两个点：**
- `sync: false` 表示"这个值不写在文件里，去 Render 后台填"——这样密钥不会进 Git
- `plan: free` 必须写，不写默认是付费的

---

## 三、那个绕不开的坑：数据会丢

### 为什么会丢

Render 免费层的文件系统是**临时的**。每次重新部署、或者服务长时间休眠后被唤醒，`puzzle.db` 这个文件都会被重置成初始状态。

**具体表现**：你今天注册的账号、收藏的谜题，明天可能就没了。

### 为什么可以接受

对**简历演示项目**来说，这其实无所谓：
- 面试官点开链接，看到 `/docs` 能打开、能调通接口，目的就达到了
- 他不需要你三个月前的收藏记录
- 改动 1 已经做了"自动重建 + 塞初始数据"，所以每次重启后都是"一个干净的、有 3 条谜题的新库"

### 如果实在不想丢数据（三条路）

| 方案 | 成本 | 麻烦程度 |
| -- | -- | -- |
| 接受丢失，用改动 1 的自动重建 | ¥0 | ⭐ 最简单 |
| 换 Render 免费 Postgres | ¥0，但 **30 天后过期** | ⭐⭐ 要改 `db.py` 连接串 |
| 升级付费 + 挂持久磁盘 | $7/月起（约 ¥50） | ⭐⭐⭐ 要绑卡 |

**我的建议：先用方案一。** 等这个项目真的要给很多人用了，再考虑升级。

---

## 四、部署步骤（跟着点就行）

### 第 1 步：代码先推上 GitHub

部署前，把上面的改动提交推上去：

```powershell
cd D:\fastapi-day1
git add .
git commit -m "部署适配：启动自动建表 + gunicorn + render.yaml"
git -c http.sslVerify=false push
```

> 记得樱花猫要开着，`-c http.sslVerify=false` 不能少（见 DAY5.md 末尾的推送备忘）。

---

### 第 2 步：注册 Render

1. 浏览器打开 **https://render.com**
2. 点 **Get Started** → 选 **GitHub** 登录（用你的 `123123-cmd-web` 账号授权）
3. 授权时选 **Only select repositories**，只勾 `hanzi-riddle-box` 这一个（别给全部权限）

> Render 免费层**不需要绑信用卡**。如果它要你绑，先看看能不能跳过。

---

### 第 3 步：新建 Web Service

1. 登录后点右上角 **New +** → **Web Service**
2. 选 **Build and deploy from a Git repository** → Next
3. 找到 `hanzi-riddle-box`，点 **Connect**

---

### 第 4 步：填配置

页面会问你一堆，这样填：

| 字段 | 填什么 |
| -- | -- |
| **Name** | `hanzi-riddle-box`（这个名字会变成网址前缀） |
| **Region** | 选 **Singapore**（离国内最近，快一点） |
| **Branch** | `master` |
| **Runtime** | `Python 3` |
| **Build Command** | `pip install -r requirements.txt` |
| **Start Command** | `gunicorn main:app -w 2 -k uvicorn.workers.UvicornWorker --bind 0.0.0.0:$PORT` |
| **Instance Type** | **Free**（一定要选这个，默认可能是付费的） |

> 如果你建了 `render.yaml`，这些可能已经自动填好了，检查一遍就行。

---

### 第 5 步：填环境变量（关键！）

往下滚，找到 **Environment Variables**，加这三条：

| Key | Value |
| -- | -- |
| `DEEPSEEK_API_KEY` | 你的真实 key（`sk-...`） |
| `JWT_SECRET` | 重新生成一个，**别用本地那个** |
| `JWT_EXPIRE_HOURS` | `24` |

**JWT_SECRET 怎么生成**：本地终端敲

```powershell
python -c "import secrets; print(secrets.token_urlsafe(32))"
```

复制输出那串，粘到 Render 里。

> **为什么要重新生成**：本地那个密钥已经在你的 `.env` 里用过了，换一个更安全。反正用户重新注册一下就行。

---

### 第 6 步：点 Deploy

点最下面的 **Create Web Service**，然后就是等。

**构建过程大概 5–10 分钟**，你会看到日志一行行滚：
- 装依赖（`pip install`）
- 启动服务
- 出现 `Listening at: http://0.0.0.0:10000` 之类的字样 = 成功

如果报错，往下看第六节的排查。

---

### 第 7 步：验收

部署成功后会给你一个网址，形如：

```
https://hanzi-riddle-box.onrender.com
```

依次检查：

- ☐ 打开 `https://hanzi-riddle-box.onrender.com/docs` —— Swagger 页面能出来
- ☐ 打开 `/` —— 返回项目信息 JSON
- ☐ `GET /puzzles` —— 返回 3 条初始谜题（改动 1 塞的）
- ☐ 调一次 `POST /ai/puzzle`（传 `{"word":"森"}`）—— AI 能出谜题
- ☐ 注册一个账号 → 登录拿 token → 收藏一条谜题

**第一次访问会慢**：因为服务在休眠，唤醒要等约 1 分钟。等一会儿就好，不是坏了。

---

## 五、以后怎么更新

改完代码，只要推 GitHub，Render 会自动重新部署：

```powershell
git add .
git commit -m "改了什么"
git -c http.sslVerify=false push
```

等 3–5 分钟，新版本就上线了。**不用再点任何按钮。**

---

## 六、报错了怎么查

### 情况 1：构建失败（Build failed）

点进服务 → **Logs** 标签，看最后几行红字。常见原因：
- `requirements.txt` 里有包装不上 → 检查版本号是不是写死了不存在的版本
- Python 版本不对 → 在环境变量里加 `PYTHON_VERSION=3.12.15`

### 情况 2：部署成功但一访问就 500

九成是**没建表**。检查：
- `main.py` 里 `init_db()` 有没有被 `lifespan` 调用
- 日志里有没有 `no such table: puzzles`

### 情况 3：`/ai/puzzle` 返回 503

环境变量没填对。去 **Environment** 标签检查 `DEEPSEEK_API_KEY` 是不是空的、有没有多余空格。

### 情况 4：页面打不开、一直转圈

- 可能是休眠唤醒中，等 1 分钟
- 可能是国内网络问题，开代理试试
- 去 Render 后台看服务状态是不是 `Live`

---

## 七、这份方案的"体检报告"

| 维度 | 评价 |
| -- | -- |
| 花钱 | ⭐⭐⭐⭐⭐ 0 元 |
| 上手难度 | ⭐⭐⭐ 要改 3 处代码 + 网页点几步 |
| 演示效果 | ⭐⭐⭐⭐ 能调通所有接口，但首次访问要等 1 分钟 |
| 数据可靠性 | ⭐⭐ 重启就丢（可接受） |
| 国内访问 | ⭐⭐ 不稳定，可能要代理 |
| 简历价值 | ⭐⭐⭐⭐⭐ "有线上 demo 可点" 比"只有代码"强很多 |

**一句话总结**：花 0 元、半小时，换一个能写进简历的在线链接。数据会丢、国内可能慢，但对演示来说完全够用。

---

## 八、部署完之后

把网址记下来，简历里这样写：

> **汉字谜盒**（[在线体验](https://hanzi-riddle-box.onrender.com/docs)）
> FastAPI + SQLAlchemy + DeepSeek，支持 AI 出谜、JWT 鉴权、个人收藏。

> 提示：如果面试官反馈打不开，大概率是休眠唤醒慢，让他等 1 分钟再刷新即可。
