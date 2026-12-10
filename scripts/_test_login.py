"""POST /auth/login 的验收：重点验证「要表单、不要 JSON」以及 401 的模糊提示。"""

import os

import jwt
from dotenv import load_dotenv
from fastapi.testclient import TestClient

from main import app

load_dotenv()
client = TestClient(app)


def show(label, resp):
    print(f"{label}")
    print(f"   {resp.status_code}  {resp.json() if resp.content else ''}")


print("=== 1. 正确的用户名和密码（用 form 发）===")
ok = client.post("/auth/login", data={"username": "alice", "password": "secret123"})
show("alice / secret123", ok)

print("\n=== 2. 密码错（应该 401）===")
show("alice / wrongpass", client.post(
    "/auth/login", data={"username": "alice", "password": "wrongpass"}))

print("\n=== 3. 用户不存在（也是 401，提示必须一模一样）===")
show("nobody / secret123", client.post(
    "/auth/login", data={"username": "nobody", "password": "secret123"}))

print("\n=== 4. 用 JSON 发（错误格式，应该 422）===")
show("json 请求体", client.post(
    "/auth/login", json={"username": "alice", "password": "secret123"}))

print("\n=== 5. 拿到的 token 里装了什么 ===")
if ok.status_code == 200:
    body = ok.json()
    print("   token_type:", body["token_type"])
    tok = body["access_token"]
    print("   token 前 50 位:", tok[:50] + "...")
    payload = jwt.decode(tok, os.getenv("JWT_SECRET"), algorithms=["HS256"])
    print("   payload:", payload)
    print("   sub（也就是用户 id）:", payload["sub"])
else:
    print("   [!] 第 1 组没通过，拿不到 token")
