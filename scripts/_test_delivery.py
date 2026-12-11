"""交付化验收：首页、依赖清单、环境变量模板、无 key 时的 503。"""

import importlib
import os
import sys
from pathlib import Path
from unittest.mock import patch

from fastapi import FastAPI
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parent.parent

print("=== 1. 首页信息 ===")
sys.path.insert(0, str(ROOT))
from main import app
from errors import register_error_handlers

# 加了前端页面之后：/ 返回 HTML 页面，JSON 门牌挪到了 /info
r = TestClient(app).get("/info")
data = r.json()
print(f"   /info  {r.status_code}  {data}")
home_ok = (data.get("name") == "汉字谜盒 API"
           and "docs" in data and "endpoints" in data)

page = TestClient(app).get("/")
ctype = page.headers.get("content-type", "")
print(f"   /      {page.status_code}  {ctype}")
page_ok = page.status_code == 200 and "text/html" in ctype and "charset=utf-8" in ctype

print("\n=== 2. requirements.txt ===")
req = (ROOT / "requirements.txt").read_text(encoding="utf-8")
required = ["fastapi", "uvicorn", "pydantic", "sqlalchemy",
            "httpx", "python-dotenv", "pyjwt", "bcrypt", "python-multipart"]
missing = [p for p in required if p not in req]
print(f"   共 {len([l for l in req.splitlines() if l.strip()])} 个包，缺: {missing or '无'}")
req_ok = not missing

print("\n=== 3. .env.example ===")
env_ex = (ROOT / ".env.example").read_text(encoding="utf-8")
keys = ["DEEPSEEK_API_KEY", "JWT_SECRET", "JWT_EXPIRE_HOURS"]
env_ok = all(k in env_ex for k in keys)
print(f"   三个键都在: {env_ok}")

print("\n=== 4. 没有 API key 时，/ai/hint 返回什么 ===")
# 不碰真实的 .env：拦住 load_dotenv，并清掉环境变量，再重新加载 ai 模块
os.environ.pop("DEEPSEEK_API_KEY", None)
with patch("dotenv.load_dotenv"):
    sys.modules.pop("routers.ai", None)
    import routers.ai as ai

print(f"   模块读到的 key: {repr(ai.DEEPSEEK_API_KEY)}")
probe = FastAPI()
register_error_handlers(probe)   # 和真实服务一样装上错误处理器
probe.include_router(ai.router)
r = TestClient(probe).post("/ai/hint", json={"word": "明"})
print(f"   状态码: {r.status_code}")
print(f"   响应  : {r.json()}")
no_key_ok = (r.status_code == 503
             and "DEEPSEEK_API_KEY" in r.json().get("message", "")
             and "code" in r.json())

# 还原：重新加载回带 key 的版本，避免影响同进程里其他东西
sys.modules.pop("routers.ai", None)
importlib.import_module("routers.ai")

print("\n" + "=" * 60)
print("核对清单")
print("=" * 60)
checks = [
    ("/info 返回项目信息", home_ok),
    ("/ 返回 HTML 游戏页面（含 charset）", page_ok),
    ("requirements.txt 九个包齐全", req_ok),
    (".env.example 三个键齐全", env_ok),
    ("无 key 时返回 503 + 中文提示 + 统一格式", no_key_ok),
]
for title, ok in checks:
    print(f"  [{'通过' if ok else '未通过'}] {title}")

print("=" * 60)
failed = [t for t, ok in checks if not ok]
if failed:
    print(f"未通过 {len(failed)} 项: {failed}")
    sys.exit(1)
print("全部通过")
sys.exit(0)
