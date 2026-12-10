"""GET /auth/me 的验收：六种情况，看 get_current_user 是不是真的守住了门。"""

import os
from datetime import datetime, timedelta, timezone

import jwt
from dotenv import load_dotenv
from fastapi.testclient import TestClient

from main import app

load_dotenv()
client = TestClient(app)
secret = os.getenv("JWT_SECRET")


def show(label, resp):
    body = resp.json() if resp.content else ""
    print(f"{label}")
    print(f"   {resp.status_code}  {body}")


def auth(tok):
    return {"Authorization": f"Bearer {tok}"}


print("=== 0. 先登录，拿一张真 token ===")
r = client.post("/auth/login", data={"username": "alice", "password": "secret123"})
token = r.json()["access_token"]
print("   token 前 40 位:", token[:40] + "...")

print("\n=== 1. 什么都不带 ===")
show("没有 Authorization 头", client.get("/auth/me"))

print("\n=== 2. 乱写一串 ===")
show("Bearer abc.def.ghi", client.get("/auth/me", headers=auth("abc.def.ghi")))

print("\n=== 3. 过期的 token ===")
expired = jwt.encode(
    {"sub": "1", "exp": datetime.now(timezone.utc) - timedelta(hours=1)},
    secret, algorithm="HS256")
show("一小时前就过期了", client.get("/auth/me", headers=auth(expired)))

print("\n=== 4. 用猜的密钥签的 token ===")
forged = jwt.encode(
    {"sub": "1", "exp": datetime.now(timezone.utc) + timedelta(hours=1)},
    "x" * 40, algorithm="HS256")
show("签名是伪造的", client.get("/auth/me", headers=auth(forged)))

print("\n=== 5. 签名是真的，但那个用户不存在 ===")
ghost = jwt.encode(
    {"sub": "99999", "exp": datetime.now(timezone.utc) + timedelta(hours=1)},
    secret, algorithm="HS256")
show("sub=99999", client.get("/auth/me", headers=auth(ghost)))

print("\n=== 6. 真 token ===")
show("正常访问", client.get("/auth/me", headers=auth(token)))
