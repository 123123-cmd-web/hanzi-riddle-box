# 汉字谜盒

一个用 FastAPI 写的汉字谜题后端。支持谜题管理、用户注册登录（JWT）、个人收藏，以及调用 DeepSeek 生成 AI 提示。

## 技术栈

- FastAPI 0.165 + Pydantic v2
- SQLAlchemy 2.1 + SQLite
- JWT 鉴权（PyJWT + bcrypt 密码哈希）
- DeepSeek API（AI 提示）

## 本地启动

```bash
git clone <你的仓库地址>
cd fastapi-day1
python -m venv .venv
.venv\Scripts\activate          # Windows
pip install -r requirements.txt
copy .env.example .env           # 然后填入你自己的 key
uvicorn main:app --reload
