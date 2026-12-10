"""列出应用当前对外暴露的所有路由。

每次加完 router 或接口后跑一下：
    .venv/Scripts/python.exe _routes.py

不报错 = main.py 的 include 写对了；表里出现了新路径 = 接口真的挂上了。
"""

from main import app

spec = app.openapi()
rows = []
for path, ops in spec["paths"].items():
    for method, op in ops.items():
        rows.append((path, method.upper(), ",".join(op.get("tags", [])) or "-"))

if not rows:
    print("一个路由都没有")
    raise SystemExit(0)

width = max(len(r[0]) for r in rows)
print(f"{'方法':<8} {'路径':<{width}} 标签")
print("-" * (width + 18))
for path, method, tags in rows:
    print(f"{method:<8} {path:<{width}} {tags}")
print(f"\n共 {len(rows)} 个接口")
