"""AI 相关路由：测速 + 生成提示语。"""

import asyncio
import os

import httpx
from dotenv import load_dotenv
from fastapi import APIRouter, HTTPException

from schemas import HintRequest, HintResponse

load_dotenv()
DEEPSEEK_API_KEY = os.getenv("DEEPSEEK_API_KEY", "")
DEEPSEEK_URL = "https://api.deepseek.com/chat/completions"

router = APIRouter(prefix="/ai", tags=["AI"])


@router.get("/ping")
async def ai_ping():
    await asyncio.sleep(1)
    return {"ok": True, "took": "1s"}


@router.post("/hint", response_model=HintResponse)
async def ai_hint(req: HintRequest):
    if not DEEPSEEK_API_KEY:
        raise HTTPException(status_code=503, detail="未配置 DEEPSEEK_API_KEY，请检查 .env 文件")

    payload = {
        "model": "deepseek-chat",
        "messages": [
            {
                "role": "system",
                "content": "你是汉字谜语助手。只输出一句提示语，不超过30字，不加引号、不加解释。",
            },
            {
                "role": "user",
                "content": f"谜底是「{req.word}」，难度 {req.difficulty}。写出这一句提示语。",
            },
        ],
        "max_tokens": 100,
    }
    headers = {"Authorization": f"Bearer {DEEPSEEK_API_KEY}"}

    try:
        async with httpx.AsyncClient(timeout=20) as client:
            resp = await client.post(DEEPSEEK_URL, json=payload, headers=headers)
    except httpx.TimeoutException:
        raise HTTPException(status_code=504, detail="AI 服务超时，请稍后重试")
    except httpx.RequestError as exc:
        raise HTTPException(status_code=503, detail=f"无法连接 AI 服务：{exc}")

    if resp.status_code != 200:
        raise HTTPException(
            status_code=502, detail=f"AI 服务返回 {resp.status_code}：{resp.text[:200]}"
        )

    data = resp.json()
    hint = data["choices"][0]["message"]["content"].strip()
    return {"word": req.word, "hint": hint}