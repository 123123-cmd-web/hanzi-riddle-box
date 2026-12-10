"""POST /auth/register 的验收：不启服务，用 TestClient 直接发请求。"""

import sqlite3

from fastapi.testclient import TestClient

from main import app

client = TestClient(app)

# 清掉上一轮的测试账号，保证每次重跑结果一致（只删这三个测试名，不动真实数据）
conn = sqlite3.connect("puzzle.db")
conn.execute("DELETE FROM users WHERE username IN ('alice', 'bob', 'carol')")
conn.commit()
conn.close()
print("（已清掉上一轮的测试账号 alice / bob / carol）\n")


def show(label, resp):
    body = resp.json() if resp.content else ""
    print(f"{label}")
    print(f"   {resp.status_code}  {body}")


print("=== 1. 正常注册 ===")
show("alice / secret123", client.post(
    "/auth/register", json={"username": "alice", "password": "secret123"}))

print("\n=== 2. 同名再注册一次（应该 409）===")
show("alice 再来", client.post(
    "/auth/register", json={"username": "alice", "password": "other456"}))

print("\n=== 3. 密码太短（应该 422）===")
show("password=123", client.post(
    "/auth/register", json={"username": "bob", "password": "123"}))

print("\n=== 4. 用户名太长（应该 422）===")
show("username 21 位", client.post(
    "/auth/register", json={"username": "a" * 21, "password": "secret123"}))

print("\n=== 5. 库里真实存了什么 ===")
conn = sqlite3.connect("puzzle.db")
for r in conn.execute("SELECT id, username, hashed_password, created_at FROM users"):
    print(f"   id={r[0]}  username={r[1]}")
    print(f"   hashed_password={r[2]}")
    print(f"   长度 {len(r[2])}  是明文吗: {'secret123' in r[2]}")
    print(f"   created_at={r[3]}")
conn.close()

print("\n=== 6. 响应里有没有泄露哈希 ===")
resp = client.post("/auth/register", json={"username": "carol", "password": "secret123"})
print("   返回字段:", sorted(resp.json()))
print("   含 hashed_password:", "hashed_password" in resp.json())
