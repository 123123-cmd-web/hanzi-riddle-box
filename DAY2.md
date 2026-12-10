# Day 2 验收清单

> 配套 `DAY1.md` 使用。
> 用法：每完成一项就打勾。**打不了勾的，不要往下走**——后面模块都建在前面之上。

---

## 进度总览

| 模块 | 目标 | 预计 | 状态 |
| --- | --- | --- | --- |
| A | 自己写一个完整资源（收藏功能） | 2 h | ☐ |
| B | 依赖注入，消灭重复的 404 | 3 h | ☐ |
| C | 异步 + 接上 DeepSeek | 3 h | ☐ |

顺序不能跳。B 建立在 A 的重复代码之上，先有痛感才懂抽象。

---

## 模块 A：加一个「收藏」资源

### 要做什么

给「汉字谜盒」加三个接口：

| 方法 | 路径 | 作用 | 期望状态码 |
| --- | --- | --- | --- |
| POST | `/favorites` | 收藏一条谜题 | 201 |
| GET | `/favorites` | 列出所有收藏 | 200 |
| DELETE | `/favorites/{fav_id}` | 取消收藏 | 204 |

需要你自己新建的东西：

- 一个请求模型（至少要含 `puzzle_id: int`）
- 一个响应模型（含 `id`、`puzzle_id`、`created_at` 之类）
- 一个存储字典（模仿 `_puzzles`，注意要写在**模块顶层**）
- 一个号码机（模仿 `_ids`）

**提示**：收藏一个不存在的谜题，应该 404。这个判断你要自己写。

### 验收标准

**A1 三个接口都出现在 `/docs` 里**

- [ ] 打开 `http://127.0.0.1:8000/docs`，能看到 `POST /favorites`、`GET /favorites`、`DELETE /favorites/{fav_id}` 三条
- [ ] `POST /favorites` 那一栏的 Successful Response 写着 **201**，不是 200

> 验证方法：`/docs` 页面直接看。看不到就说明服务没重启，或装饰器写错了。

---

**A2 新建返回完整数据**

- [ ] 在 `/docs` 里先 `POST /puzzles` 建一条谜题，记下它的 id
- [ ] 再 `POST /favorites`，body 填 `{"puzzle_id": 那个id}`
- [ ] 返回 201，且 body 里有 `id`、`puzzle_id`、`created_at`

> 如果返回里**少了某个你明明传了的字段**，回去查三处：Request 模型、拼 item 的字典、Response 模型。（就是 `hint_count` 那个坑）

---

**A3 收藏不存在的谜题要 404**

- [ ] `POST /favorites`，body 填 `{"puzzle_id": 99999}`
- [ ] 返回 **404**，不是 500，也不是 201
- [ ] `detail` 是人话，比如「谜题 99999 不存在」

> 这条对应 README 常说的「业务校验」——框架不管你，你自己写 `raise HTTPException(404, ...)`。

---

**A4 DELETE 返回 204 且 body 为空**

- [ ] 先 `GET /favorites` 确认有几条，记下某条的 `id`
- [ ] `DELETE /favorites/{那个id}`
- [ ] 状态码是 **204**
- [ ] Response body **是空的**（不是 `{}`，不是 `null`，什么都不显示）
- [ ] 再 `GET /favorites`，条数确实少了一条

> 204 的写法：`@app.delete(..., status_code=204)`，并且函数里 **不要 return 任何东西**。
> 如果你写了 `return {"ok": True}`，FastAPI 会报错——204 不允许有响应体。

---

**A5 删除不存在的收藏也返回 404**

- [ ] `DELETE /favorites/99999`
- [ ] 返回 404，不是 204

> 这条容易漏。删除时也要先判断存不存在。

### 卡住了怎么办

| 现象 | 原因 |
| --- | --- |
| `/docs` 里看不到新接口 | 装饰器写错了，或服务没重启（看终端有没有 `Reloading`） |
| 返回 405 Method Not Allowed | `@app.post` 写成了 `@app.get` |
| 返回 422 说 `puzzle_id` 缺失 | 请求体没包在 `{}` 里，或字段名拼错 |
| 204 报错 `Response content longer than...` | 函数里有 `return`，删掉 |
| 收藏了但 GET 列表是空的 | 存储字典写在函数里了，要挪到模块顶层 |

---

## 模块 B：依赖注入（Dependencies）

### 要做什么

做完 A 之后，你会发现「查 id → 不存在就 404」这段代码出现了至少三遍。

**第一步**，把它抽成一个函数：

```python
def get_puzzle_or_404(puzzle_id: int) -> dict:
    item = _puzzles.get(puzzle_id)
    if item is None:
        raise HTTPException(404, f"谜题 {puzzle_id} 不存在")
    return item
```

**第二步**，在路由里用 `Depends` 引用它，删掉函数里重复的查找逻辑。

**第三步**，再抽一个分页 依赖，让两个列表接口共用：

```python
def pagination(limit: int = 10, offset: int = 0) -> dict:
    return {"limit": limit, "offset": offset}
```

### 验收标准

**B1 `get_puzzle` 的函数体缩到一行**

- [ ] 改完之后，`get_puzzle` 只剩下一句 `return puzzle`（或类似），**没有任何 if 判断**
- [ ] 找到不存在的 id，依然返回 404（行为没变）

> 这条是核心验收：**行为不变，代码变短**，才叫重构成功。

---

**B2 依赖里的参数自动出现在 `/docs`**

- [ ] 打开 `/docs`，`GET /puzzles/{puzzle_id}` 那个 `{puzzle_id}` 输入框**还在**
- [ ] 你没在路由函数里写 `puzzle_id`，但文档上还能看到它

> 这是 FastAPI 的魔法，也是它比 Flask 强的地方：依赖链上的参数会自动汇总到文档。

---

**B3 分页参数出现在列表接口上**

- [ ] `GET /puzzles` 的 `/docs` 页面里，除了 `limit`、`difficulty`，还多了 `offset`
- [ ] 传 `?limit=2&offset=1` 能生效

---

**B4 故意把依赖改坏，确认它在生效**

- [ ] 把 `get_puzzle_or_404` 里的 `raise HTTPException` 注释掉，改成 `return None`
- [ ] 访问一个不存在的 id，确认现在**不再返回 404**（可能 500 或返回 null）
- [ ] 改回来

> 这一步是自证：**证明你的 404 真的来自这个依赖**，不是别处碰巧拦的。

### 为什么这条重要

面试常问「FastAPI 和 Flask 有什么区别」。

标准答案里排前两位的就是：**依赖注入**和**自动文档**。

而依赖注入的实际价值就一句话：**同一段前置逻辑，写一次，所有接口共用。** 权限校验、分页、数据库连接、当前用户——全靠它。

---

## 模块 C：异步 + DeepSeek

### 第一步：先跑通一个假接口

不要一上来就接 DeepSeek。先证明你懂 `async`：

```python
import asyncio

@app.get("/ai/ping")
async def ai_ping():
    await asyncio.sleep(1)
    return {"ok": True}
```

**关键实验**：这个接口睡 1 秒。你在它执行的同时，另开一个标签页访问 `GET /`。

- 如果 `/` 能**立刻**返回 → 恭喜，你懂异步了
- 如果 `/` 也要等 1 秒 → 说明你写成了同步（`def` 而不是 `async def`）

### 第二步：换成真的 DeepSeek

用 `httpx.AsyncClient`，不要用 `requests`（`requests` 是同步的，会把整个服务卡住）。

```python
async with httpx.AsyncClient(timeout=30) as client:
    r = await client.post(url, json=payload, headers=headers)
```

### 验收标准

**C1 假接口的并发实验通过**

- [ ] `/ai/ping` 会等 1 秒
- [ ] 等待期间，另一个标签页访问 `/` 立刻返回
- [ ] 把 `async def` 改成 `def`，重做实验——这次 `/` 会被卡住 1 秒

> 最后一步很重要：**亲眼看到区别**，比背定义有用。

---

**C2 能真的拿到 AI 回复**

- [ ] 有一个接口能把谜面发给 DeepSeek，拿回一句提示语
- [ ] 返回内容不是报错，是通顺的中文

---

**C3 key 不在代码里**

- [ ] 在项目里搜索 `sk-`，**搜不到任何 key**
- [ ] key 从环境变量读：`os.getenv("DEEPSEEK_API_KEY")`
- [ ] 有个 `.env` 或说明文件告诉别人怎么配

> 这条关系到你能不能把这个项目放进简历。**代码里出现了真 key，简历项目就废了。**

---

**C4 出错时服务不能崩**

- [ ] 把超时改成 `timeout=0.001`，调一次
- [ ] 接口返回一个友好错误（比如 504 或 503，带 `detail` 说明）
- [ ] 服务**没有整个挂掉**，紧接着访问 `/` 仍然正常

```python
try:
    r = await client.post(...)
except httpx.TimeoutException:
    raise HTTPException(504, "AI 服务超时，请稍后再试")
```

> 这是「能不能上线」的分水岭。外部服务一定会挂，你的服务不能跟着挂。
 
---

## 今天不做

明确划掉，避免贪多：

- ❌ 数据库（SQLite / MySQL）—— Day 3
- ❌ 前端页面 —— 有 `/docs` 就够
- ❌ 用户认证、JWT —— 还早
- ❌ Docker、部署 —— Day 4 以后
- ❌ pytest 正式测试框架 —— 会写断言就够了

**四个「不做」比三个「要做」更重要。** 现在最该防的是摊子铺太大。

---

## 通用自查：三个问题

每次写完一个接口，问自己三句：

1. **客人能交上来吗？** → 检查 Request 模型
2. **我存下来了吗？** → 检查拼 item 的字典
3. **客人能看到吗？** → 检查 Response 模型

三处缺一处，字段就会「凭空消失」，而且**不报错**。

---

## 完成标志

今天真正做完的标准，不是「看完教程」，而是：

- [ ] 我能不看笔记，从空白文件写出一个带校验的 POST 接口
- [ ] 我能说清 200 / 201 / 204 / 404 / 422 分别在什么情况下用
- [ ] 我能解释 `Depends` 解决了什么问题，为什么它比复制粘贴好
- [ ] 我的项目里没有明文 key

四条都能做到，Day 2 就算过了。
