"""验收脚本：玩家视角的接口（/play/*）与前端页面。

跑法（项目根目录）：
    python -m scripts._test_play

全部走 TestClient（进程内调用），不起服务、不花钱、不联网。
"""

import sys

from fastapi.testclient import TestClient

from db import SessionLocal
from db_models import Puzzle
from main import app

client = TestClient(app)
FAILED: list[str] = []


def check(name: str, cond: bool, detail: str = "") -> None:
    if cond:
        print(f"  [OK] {name}")
    else:
        print(f"  [未通过] {name}  {detail}")
        FAILED.append(name)


def real_word(puzzle_id: int) -> str:
    """从库里直接拿谜底，用来做"猜对"的测试。"""
    db = SessionLocal()
    try:
        p = db.get(Puzzle, puzzle_id)
        return p.word if p else ""
    finally:
        db.close()


def test_random_puzzle() -> None:
    print("\n[1] GET /play/puzzle 出题（不能泄露谜底）")
    r = client.get("/play/puzzle")
    check("状态码 200", r.status_code == 200, f"实际 {r.status_code} {r.text[:120]}")

    if r.status_code != 200:
        return

    body = r.json()
    check("有 riddle（谜面）且非空", bool(body.get("riddle")), f"实际 {body.get('riddle')!r}")
    check("有 id", isinstance(body.get("id"), int), f"实际 {body.get('id')}")
    check("有 length（谜底字数）", isinstance(body.get("length"), int), f"实际 {body.get('length')}")
    check("有 difficulty", bool(body.get("difficulty")), f"实际 {body.get('difficulty')}")
    check("不含 word 字段（不剧透谜底）", "word" not in body, f"返回体键: {list(body.keys())}")


def test_random_is_random() -> None:
    print("\n[2] 多次出题应该抽到不同的题")
    ids = set()
    for _ in range(8):
        r = client.get("/play/puzzle")
        if r.status_code == 200:
            ids.add(r.json()["id"])
    check("抽到 2 种以上不同题目", len(ids) >= 2, f"实际只抽到 {ids}")


def test_puzzle_by_id() -> None:
    print("\n[3] GET /play/puzzle/{id} 按编号取题")
    first = client.get("/play/puzzle")
    pid = first.json()["id"] if first.status_code == 200 else 1

    r = client.get(f"/play/puzzle/{pid}")
    check(f"取 id={pid} 状态码 200", r.status_code == 200, f"实际 {r.status_code}")
    if r.status_code == 200:
        check("返回的就是这道题", r.json()["id"] == pid)
        check("不含 word 字段", "word" not in r.json())

    r404 = client.get("/play/puzzle/99999")
    check("不存在的编号返回 404", r404.status_code == 404, f"实际 {r404.status_code}")


def test_guess_correct() -> None:
    print("\n[4] POST /play/guess 猜对")
    first = client.get("/play/puzzle")
    body = first.json()
    pid = body["id"]
    answer = real_word(pid)

    r = client.post("/play/guess", json={"puzzle_id": pid, "guess": answer})
    check("状态码 200", r.status_code == 200, f"实际 {r.status_code}")
    res = r.json()
    check("correct = true", res.get("correct") is True, f"实际 {res}")
    check("返回谜底", res.get("answer") == answer, f"实际 {res.get('answer')!r} 期望 {answer!r}")


def test_guess_wrong() -> None:
    print("\n[5] POST /play/guess 猜错（不能剧透）")
    first = client.get("/play/puzzle")
    pid = first.json()["id"]

    r = client.post("/play/guess", json={"puzzle_id": pid, "guess": "龘"})
    check("状态码 200", r.status_code == 200, f"实际 {r.status_code}")
    res = r.json()
    check("correct = false", res.get("correct") is False, f"实际 {res}")
    check("不返回谜底", res.get("answer") is None, f"实际 {res.get('answer')!r}")
    check("给了提示", bool(res.get("hint")), f"实际 {res.get('hint')!r}")


def test_guess_trims_space() -> None:
    print("\n[6] 猜测前后带空格也算对")
    first = client.get("/play/puzzle")
    pid = first.json()["id"]
    answer = real_word(pid)

    r = client.post("/play/guess", json={"puzzle_id": pid, "guess": f"  {answer}  "})
    check("带空格仍判对", r.json().get("correct") is True, f"实际 {r.json()}")


def test_guess_validation() -> None:
    print("\n[7] 参数校验与错误处理")
    r = client.post("/play/guess", json={"puzzle_id": 1, "guess": ""})
    check("空猜测返回 422", r.status_code == 422, f"实际 {r.status_code}")

    r = client.post("/play/guess", json={"puzzle_id": 99999, "guess": "明"})
    check("不存在的题目返回 404", r.status_code == 404, f"实际 {r.status_code}")


def test_frontend_page() -> None:
    print("\n[8] 根路径返回游戏页面")
    r = client.get("/")
    check("状态码 200", r.status_code == 200, f"实际 {r.status_code}")
    ctype = r.headers.get("content-type", "")
    check("Content-Type 是 text/html", "text/html" in ctype, f"实际 {ctype}")
    check("带 charset=utf-8", "charset=utf-8" in ctype, f"实际 {ctype}")
    check("页面标题含「汉字谜盒」", "汉字谜盒" in r.text)
    check("引用了 /play/puzzle 接口", "/play/puzzle" in r.text)

    r = client.get("/info")
    check("/info 仍有 JSON 门牌", r.status_code == 200 and "汉字谜盒" in r.text, f"实际 {r.status_code}")

    r = client.get("/docs")
    check("/docs 仍可访问", r.status_code == 200, f"实际 {r.status_code}")


def main() -> None:
    test_random_puzzle()
    test_random_is_random()
    test_puzzle_by_id()
    test_guess_correct()
    test_guess_wrong()
    test_guess_trims_space()
    test_guess_validation()
    test_frontend_page()

    print("\n" + "=" * 44)
    if FAILED:
        print(f"未通过 {len(FAILED)} 项: {FAILED}")
        sys.exit(1)
    print("全部通过")
    sys.exit(0)


if __name__ == "__main__":
    main()
