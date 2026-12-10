"""C 部分第一步验收：统一错误格式。

跑法（从项目根目录）：python -m scripts._test_errors
"""

from fastapi import FastAPI
from fastapi.testclient import TestClient

from errors import register_error_handlers
from main import app

client = TestClient(app)


def show(title, r):
    data = r.json()
    keys = sorted(data.keys())
    print(f"  [{title}] {r.status_code}  字段={keys}")
    print(f"  message: {data.get('message')}")


print("=== 1. 自己 raise 的 404 ===")
show("404", client.get("/puzzles/999"))

print("\n=== 2. Pydantic 校验 422 ===")
r = client.post("/puzzles", json={"word": "字", "difficulty": "随便"})
show("422", r)
print(f"  保留 detail: {'detail' in r.json()}（长度 {len(r.json().get('detail', []))}）")

print("\n=== 3. 路径不存在（Starlette 抛的 404）===")
show("404", client.get("/no-such-page"))

print("\n=== 4. 没带 token 的 401 ===")
show("401", client.get("/favorites"))

print("\n=== 5. 未捕获异常 500（用独立 app 测，不污染主 app）===")
boom = FastAPI()
register_error_handlers(boom)


@boom.get("/boom")
def explode():
    raise RuntimeError("连库串 postgresql://user:secret@host/db 泄露了")


boom_client = TestClient(boom, raise_server_exceptions=False)
r = boom_client.get("/boom")
show("500", r)
leaked = "secret" in r.text
print(f"  内部信息泄露了吗: {leaked}   ← 必须是 False")
