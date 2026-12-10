"""B 部分验收：收藏接口的登录要求与归属隔离。

跑法：.venv/Scripts/python.exe _test_favorites_auth.py
"""

import sqlite3

from fastapi.testclient import TestClient

from main import app

client = TestClient(app)


def login(username: str, password: str) -> str:
    r = client.post("/auth/login", data={"username": username, "password": password})
    assert r.status_code == 200, f"登录失败 {r.status_code} {r.text}"
    return r.json()["access_token"]


def hdr(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


# 清掉上一轮可能残留的测试数据
conn = sqlite3.connect("puzzle.db")
conn.execute("DELETE FROM favorites WHERE puzzle_id IN (3, 4)")
conn.commit()
conn.close()
print("（已清理 puzzle_id=3/4 的收藏记录）\n")

alice = login("alice", "secret123")
carol = login("carol", "secret123")
print(f"alice token: {alice[:30]}...")
print(f"carol token: {carol[:30]}...")

print("\n=== 1. 不带 token 调三个接口，应该全部 401 ===")
r = client.get("/favorites")
print(f"  GET    /favorites      -> {r.status_code}  {r.json()}")
r = client.post("/favorites", json={"puzzle_id": 3})
print(f"  POST   /favorites      -> {r.status_code}  {r.json()}")
r = client.delete("/favorites/1")
print(f"  DELETE /favorites/1    -> {r.status_code}  {r.json()}")

print("\n=== 2. alice 收藏谜题3 ===")
r = client.post("/favorites", json={"puzzle_id": 3}, headers=hdr(alice))
print(f"  {r.status_code}  {r.json()}")
alice_fav = r.json().get("id")

print("\n=== 3. carol 也收藏谜题3（迁移前这里会是 409）===")
r = client.post("/favorites", json={"puzzle_id": 3}, headers=hdr(carol))
print(f"  {r.status_code}  {r.json()}")
carol_fav = r.json().get("id")

print("\n=== 4. 两个人各自看自己的列表 ===")
r = client.get("/favorites", headers=hdr(alice))
print(f"  alice 看到 {len(r.json())} 条: {[f['puzzle_id'] for f in r.json()]}")
r = client.get("/favorites", headers=hdr(carol))
print(f"  carol 看到 {len(r.json())} 条: {[f['puzzle_id'] for f in r.json()]}")

print("\n=== 5. 越权删除：alice 去删 carol 的收藏 ===")
r = client.delete(f"/favorites/{carol_fav}", headers=hdr(alice))
print(f"  DELETE /favorites/{carol_fav} (carol的) -> {r.status_code}  {r.json()}")

conn = sqlite3.connect("puzzle.db")
still = conn.execute("SELECT COUNT(*) FROM favorites WHERE id = ?", (carol_fav,)).fetchone()[0]
conn.close()
print(f"  carol 那条还在吗：{'在' if still else '没了'}")

print("\n=== 6. alice 删自己的 ===")
r = client.delete(f"/favorites/{alice_fav}", headers=hdr(alice))
print(f"  DELETE /favorites/{alice_fav} (自己的) -> {r.status_code}")

print("\n=== 7. alice 重复收藏谜题3（先重新收藏一次）===")
r = client.post("/favorites", json={"puzzle_id": 3}, headers=hdr(alice))
print(f"  第一次 -> {r.status_code}")
r = client.post("/favorites", json={"puzzle_id": 3}, headers=hdr(alice))
print(f"  第二次 -> {r.status_code}  {r.json()}")

print("\n=== 8. 库里最终状态 ===")
conn = sqlite3.connect("puzzle.db")
for row in conn.execute(
    "SELECT f.id, u.username, f.puzzle_id FROM favorites f "
    "JOIN users u ON u.id = f.user_id ORDER BY f.id"
):
    print(f"  id={row[0]}  {row[1]:<6} 谜题{row[2]}")
conn.close()

# 清理测试数据
conn = sqlite3.connect("puzzle.db")
conn.execute("DELETE FROM favorites WHERE puzzle_id IN (3, 4)")
conn.commit()
conn.close()
print("\n（已清理测试数据，只保留原有的 puzzle_id=1）")
