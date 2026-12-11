"""验收脚本：POST /ai/puzzle 的 4 项测试。

跑法（项目根目录）：
    python -m scripts._test_ai_puzzle

第 1 项会真调 DeepSeek（花半分钱），其余三项用 mock，不花钱。
"""

import sys

from fastapi.testclient import TestClient

from db import SessionLocal
from db_models import Puzzle
from main import app

client = TestClient(app)
FAILED = []


def check(name: str, cond: bool, detail: str = "") -> None:
    if cond:
        print(f"  [OK] {name}")
    else:
        print(f"  [未通过] {name}  {detail}")
        FAILED.append(name)


def count_puzzles() -> int:
    db = SessionLocal()
    try:
        return db.query(Puzzle).count()
    finally:
        db.close()


def test_normal() -> None:
    print("\n[1] 正常生成（真调 AI）")
    before = count_puzzles()
    r = client.post("/ai/puzzle", json={"word": "森", "difficulty": "normal"})
    check("状态码 201", r.status_code == 201, f"实际 {r.status_code}")
    body = r.json() if r.status_code == 201 else {}
    check("返回带 id", isinstance(body.get("id"), int), f"实际 {body.get('id')}")
    check("返回不含 answer（防剧透）", "answer" not in body, f"返回体 {body}")
    check("hint 非空", bool(body.get("hint")), f"实际 {body.get('hint')!r}")
    check("库里条数 +1", count_puzzles() == before + 1)


def test_empty_word() -> None:
    print("\n[2] 汉字传空（Pydantic 应该拦）")
    r = client.post("/ai/puzzle", json={"word": ""})
    check("状态码 422", r.status_code == 422, f"实际 {r.status_code}")


def test_no_key() -> None:
    print("\n[3] 没配 key（应该 503）")
    import routers.ai as ai_mod
    from unittest.mock import patch

    with patch.object(ai_mod, "DEEPSEEK_API_KEY", ""):
        r = client.post("/ai/puzzle", json={"word": "森"})
    check("状态码 503", r.status_code == 503, f"实际 {r.status_code}")


def test_bad_ai_output() -> None:
    print("\n[4] AI 返回垃圾（应该 502）")
    import routers.ai as ai_mod
    from unittest.mock import AsyncMock, MagicMock, patch

    fake_resp = MagicMock()
    fake_resp.status_code = 200
    fake_resp.json.return_value = {
        "choices": [{"message": {"content": "对不起我不会"}}]
    }

    fake_client = MagicMock()
    fake_client.__aenter__ = AsyncMock(return_value=fake_client)
    fake_client.__aexit__ = AsyncMock(return_value=False)
    fake_client.post = AsyncMock(return_value=fake_resp)

    with patch.object(ai_mod.httpx, "AsyncClient", return_value=fake_client):
        r = client.post("/ai/puzzle", json={"word": "森"})
    check("状态码 502", r.status_code == 502, f"实际 {r.status_code}")


def main() -> None:
    test_normal()
    test_empty_word()
    test_no_key()
    test_bad_ai_output()

    print("\n" + "=" * 40)
    if FAILED:
        print(f"未通过 {len(FAILED)} 项: {FAILED}")
        sys.exit(1)
    print("全部通过")
    sys.exit(0)


if __name__ == "__main__":
    main()
