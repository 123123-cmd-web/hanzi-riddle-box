"""验收请求日志中间件：每个请求都要留下一行带耗时的数据。"""

import io
import logging
import re

from fastapi.testclient import TestClient

from main import app

# 自己挂一台"录音机"：把 puzzlebox 打的日志收进内存，方便逐条核对
buf = io.StringIO()
recorder = logging.StreamHandler(buf)
logger = logging.getLogger("puzzlebox")
logger.addHandler(recorder)
logger.setLevel(logging.INFO)
logger.propagate = False  # 不往上抛，避免污染终端

client = TestClient(app)


def run(title, method, path, **kwargs):
    buf.seek(0)
    buf.truncate(0)
    r = getattr(client, method)(path, **kwargs)
    log = buf.getvalue().strip()
    print(f"\n{title}")
    print(f"   状态码: {r.status_code}")
    print(f"   日志  : {log or '[空] ← 中间件还没挂上'}")
    return r.status_code, log


print("=== 1. 正常请求 ===")
s1, l1 = run("GET /puzzles/count", "get", "/puzzles/count")

print("\n=== 2. 自己 raise 的 404 ===")
s2, l2 = run("GET /puzzles/999", "get", "/puzzles/999")

print("\n=== 3. 参数校验失败的 422 ===")
s3, l3 = run("POST /puzzles（非法 difficulty）", "post", "/puzzles",
             json={"word": "字", "difficulty": "随便"})

print("\n=== 4. 没带 token 的 401 ===")
s4, l4 = run("GET /auth/me", "get", "/auth/me")

print("\n=== 5. 慢请求（/ai/ping 故意 sleep 1 秒）===")
s5, l5 = run("GET /ai/ping", "get", "/ai/ping")

print("\n" + "=" * 60)
print("核对清单")
print("=" * 60)


def ms_of(line):
    m = re.search(r"([\d.]+)ms", line)
    return float(m.group(1)) if m else None


checks = [
    ("每个请求都留了一行日志", all([l1, l2, l3, l4, l5])),
    ("日志里有方法 + 路径 + 状态码", "GET /puzzles/count -> 200" in l1),
    ("404 也被记下来了", "404" in l2 and "/puzzles/999" in l2),
    ("422 也被记下来了", "422" in l3),
    ("401 也被记下来了", "401" in l4),
    ("每行都带毫秒数", all(ms_of(x) is not None for x in [l1, l2, l3, l4, l5])),
    ("慢请求明显更慢（>500ms）", (ms_of(l5) or 0) > 500),
    ("快请求确实快（<500ms）", (ms_of(l1) or 9999) < 500),
]

for title, ok in checks:
    print(f"  [{'通过' if ok else '未通过'}] {title}")

print(f"\n  慢请求耗时: {ms_of(l5):.0f}ms   快请求耗时: {ms_of(l1):.1f}ms"
      if ms_of(l5) and ms_of(l1) else "")
