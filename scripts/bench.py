"""并发测速：同时发 N 个请求，看总耗时。

用法（服务要先起着）：
    .\\.venv\\Scripts\\python.exe bench.py /ai/ping 3

判断标准：
    总耗时 ≈ 1 秒  -> 真的并发，请求之间互不等待
    总耗时 ≈ N 秒  -> 串行了，一个办完才办下一个
"""

import asyncio
import sys
import time

import httpx

BASE = "http://127.0.0.1:8000"


async def hit(client: httpx.AsyncClient, path: str) -> int:
    resp = await client.get(path)
    return resp.status_code


async def main() -> None:
    path = sys.argv[1] if len(sys.argv) > 1 else "/ai/ping"
    n = int(sys.argv[2]) if len(sys.argv) > 2 else 3

    async with httpx.AsyncClient(base_url=BASE, timeout=30) as client:
        t0 = time.perf_counter()
        codes = await asyncio.gather(*[hit(client, path) for _ in range(n)])
        cost = time.perf_counter() - t0

    print(f"{n} 个并发请求 {path}")
    print(f"总耗时 {cost:.2f}s   状态码 {codes}")


if __name__ == "__main__":
    asyncio.run(main())
