"""每次 --reload 清空内存后，跑一次这个脚本就能造好测试数据。

用法（服务要先起着）：
    .\\.venv\\Scripts\\python.exe seed.py
"""

import json
import urllib.error
import urllib.request

BASE = "http://127.0.0.1:8000"


def post(path: str, body: dict) -> dict:
    req = urllib.request.Request(
        BASE + path,
        data=json.dumps(body).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req) as resp:
        return json.loads(resp.read().decode("utf-8"))


def get(path: str):
    with urllib.request.urlopen(BASE + path) as resp:
        return json.loads(resp.read().decode("utf-8"))


def main() -> None:
    try:
        get("/puzzles")
    except urllib.error.URLError:
        print("连不上服务，先把 uvicorn 起起来（run.bat）")
        return

    for word, diff in [("雨", "hard"), ("梦", "easy"), ("灯", "normal")]:
        item = post("/puzzles", {"word": word, "difficulty": diff})
        print(f"造谜题  id={item['id']}  {item['word']} / {item['difficulty']}")

    puzzles = get("/puzzles")
    for p in puzzles[:2]:
        fav = post("/favorites", {"puzzle_id": p["id"]})
        print(f"收藏    id={fav['id']}  -> 谜题 {fav['puzzle_id']}")

    print()
    print("现在的谜题:", [p["id"] for p in get("/puzzles")])
    print("现在的收藏:", [f["id"] for f in get("/favorites")])


if __name__ == "__main__":
    main()
