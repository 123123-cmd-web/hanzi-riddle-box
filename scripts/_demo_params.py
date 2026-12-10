"""实证：哪些参数是前端传的，哪些是服务器自己造的。

跑法：.venv/Scripts/python.exe _demo_params.py
"""
import json

from fastapi.testclient import TestClient

from main import app

client = TestClient(app)

print("=" * 70)
print("第 1 部分：FastAPI 官方说明书里，每个接口「允许前端传什么」")
print("=" * 70)
spec = app.openapi()
for path in ["/auth/me", "/favorites", "/puzzles", "/puzzles/{puzzle_id}"]:
    ops = spec["paths"].get(path, {})
    for method, op in ops.items():
        params = [p["name"] + "(" + p["in"] + ")" for p in op.get("parameters", [])]
        body = op.get("requestBody")
        body_note = "有请求体" if body else "无请求体"
        print(f"\n{method.upper():<6} {path}")
        print(f"       参数清单: {params if params else '空 —— 前端没有任何地方可传'}")
        print(f"       请求体  : {body_note}")

print("\n" + "=" * 70)
print("第 2 部分：前端硬塞 current_user / db 会怎样")
print("=" * 70)

print("\n[2-1] GET /puzzles?db=假数据库&current_user=管理员")
r = client.get("/puzzles", params={"db": "假数据库", "current_user": "管理员"})
print(f"      状态码 {r.status_code}，返回 {len(r.json())} 条谜题")
print("      -> 塞进 query 的两个字段被完全忽略，接口照常工作")

print("\n[2-2] POST /favorites 在 JSON 请求体里塞 current_user")
r = client.post("/favorites", json={"puzzle_id": 5, "current_user": {"id": 999, "username": "黑客"}})
print(f"      状态码 {r.status_code}")
print(f"      返回  {json.dumps(r.json(), ensure_ascii=False)}")
print("      -> 请求体里那个 current_user 没进数据库，FavoriteRequest 只认 puzzle_id")

print("\n[2-3] GET /auth/me 不带 token，但塞一堆东西想蒙过去")
r = client.get("/auth/me", headers={"X-User": "admin"}, params={"current_user": "admin"})
print(f"      状态码 {r.status_code}  {r.json()}")
print("      -> 门卫只看 Authorization 头，其他位置塞什么都不看")

print("\n[2-4] GET /auth/me 带上真 token")
r = client.post("/auth/login", data={"username": "alice", "password": "secret123"})
if r.status_code == 200:
    token = r.json()["access_token"]
    r2 = client.get("/auth/me", headers={"Authorization": f"Bearer {token}"})
    print(f"      状态码 {r2.status_code}  {r2.json()}")
    print("      -> 只有 Authorization 头这一个位置有效")
else:
    print(f"      登录失败 {r.status_code}，先跑 _test_register.py 建 alice")

# 清理 2-2 写进去的那条收藏
import sqlite3

conn = sqlite3.connect("puzzle.db")
conn.execute("DELETE FROM favorites WHERE puzzle_id = 5")
conn.commit()
conn.close()
print("\n（已清理 2-2 产生的测试数据）")
