"""AI 相关路由：测速 + 生成提示语。"""

import asyncio
import json
import os

import httpx
from dotenv import load_dotenv
from fastapi import APIRouter, HTTPException, Depends
from datetime import datetime, timezone

from sqlalchemy.orm import Session

from db import get_db
from db_models import Puzzle

from schemas import HintRequest, HintResponse,AIPuzzleRequest, AIPuzzleResponse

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

@router.post("/puzzle", response_model=AIPuzzleResponse, status_code=201)
async def ai_puzzle(req: AIPuzzleRequest, db: Session = Depends(get_db)):
    """给一个汉字，AI 编一道完整谜题并存进数据库。"""
    if not DEEPSEEK_API_KEY:
        raise HTTPException(status_code=503, detail="未配置 DEEPSEEK_API_KEY，请检查 .env 文件")

    payload = {
        "model": "deepseek-chat",
        "messages": [
            {
                "role": "system",
                "content": (
                    "你是汉字谜语大师。根据我给的谜底和难度，编一道谜语。"
                    "只输出 JSON，格式：{\"riddle\": \"谜面\", \"hint\": \"一句提示\"}。"
                    "不要 markdown 代码块，不要任何解释。谜面不超过 30 字，提示不超过 20 字。"
                ),
            },
            {
                "role": "user",
                "content": f"谜底是「{req.word}」，难度 {req.difficulty}。请编谜语。",
            },
        ],
        "response_format": {"type": "json_object"},
        "max_tokens": 300,
    }
    headers = {"Authorization": f"Bearer {DEEPSEEK_API_KEY}"}

    try:
        async with httpx.AsyncClient(timeout=30) as client:
            resp = await client.post(DEEPSEEK_URL, json=payload, headers=headers)
    except httpx.TimeoutException:
        raise HTTPException(status_code=504, detail="AI 服务超时，请稍后重试")
    except httpx.RequestError as exc:
        raise HTTPException(status_code=503, detail=f"无法连接 AI 服务：{exc}")

    if resp.status_code != 200:
        raise HTTPException(
            status_code=502, detail=f"AI 服务返回 {resp.status_code}：{resp.text[:200]}"
        )

    # AI 有时不听话，包一层代码块，这里先洗掉
    content = resp.json()["choices"][0]["message"]["content"].strip()
    content = content.removeprefix("```json").removeprefix("```").removesuffix("```").strip()

    try:
        parsed = json.loads(content)
        riddle = str(parsed["riddle"]).strip()
        hint = str(parsed["hint"]).strip()
    except (json.JSONDecodeError, KeyError, TypeError):
        raise HTTPException(status_code=502, detail="AI 返回格式异常，请重试")

    if not riddle:
        raise HTTPException(status_code=502, detail="AI 返回内容为空，请重试")

    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    puzzle = Puzzle(
        word=req.word,
        difficulty=req.difficulty,
        hint_count=1,
        hint=hint,
        answer=riddle,
        created_at=now,
        updated_at=now,
    )
    db.add(puzzle)
    db.commit()
    db.refresh(puzzle)
    return puzzle
