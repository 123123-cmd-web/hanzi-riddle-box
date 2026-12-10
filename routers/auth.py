"""注册与登录。整个项目只有这个文件管「你是谁」。"""

import os
from datetime import datetime, timedelta, timezone

import bcrypt
import jwt
from dotenv import load_dotenv
from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from db import get_db
from db_models import User
from schemas import Token, UserRegister, UserResponse

load_dotenv()

router = APIRouter(prefix="/auth", tags=["认证"])

# 告诉 /docs 的 Authorize 按钮：token 去 /auth/login 换
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/login")


def _secret() -> str:
    """每次调用现读，不让模块在 import 阶段就崩。"""
    key = os.getenv("JWT_SECRET", "")
    if not key:
        raise RuntimeError("未配置 JWT_SECRET，请检查 .env")
    return key


def hash_password(password: str) -> str:
    """明文 → 不可逆哈希串（随机盐已内嵌在返回值里）。"""
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def verify_password(password: str, hashed: str) -> bool:
    """用输入的密码和串里的盐重算一遍，比对摘要。"""
    return bcrypt.checkpw(password.encode("utf-8"), hashed.encode("utf-8"))


def create_access_token(user_id: int) -> str:
    """签发一个带过期时间的 JWT。"""
    hours = int(os.getenv("JWT_EXPIRE_HOURS", "24"))
    payload = {
        "sub": str(user_id),
        "exp": datetime.now(timezone.utc) + timedelta(hours=hours),
    }
    return jwt.encode(payload, _secret(), algorithm="HS256")

@router.post("/register", response_model=UserResponse, status_code=201)
def register(req: UserRegister, db: Session = Depends(get_db)):
    # 第一道：先问一遍名字有没有被占
    exists = db.scalar(select(User).where(User.username == req.username))
    if exists is not None:
        raise HTTPException(status_code=409, detail=f"用户名 {req.username} 已被占用")

    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    user = User(
        username=req.username,
        hashed_password=hash_password(req.password),
        created_at=now,
        updated_at=now,
    )

    # 第二道：兜住"两个人同时注册同名"
    try:
        db.add(user)
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail=f"用户名 {req.username} 已被占用")

    db.refresh(user)
    return user


@router.post("/login", response_model=Token)
def login(
    form: OAuth2PasswordRequestForm = Depends(),
    db: Session = Depends(get_db),
):
    user = db.scalar(select(User).where(User.username == form.username))

    # 用户不存在 和 密码不对，走同一个出口、同一个提示
    if user is None or not verify_password(form.password, user.hashed_password):
        raise HTTPException(status_code=401, detail="用户名或密码不对")

    return {
        "access_token": create_access_token(user.id),
        "token_type": "bearer",
    }


def get_current_user(
    token: str = Depends(oauth2_scheme),
    db: Session = Depends(get_db),
) -> User:
    """从请求头里的 token 认出「现在是谁」。任何需要登录的接口都依赖它。"""
    credentials_error = HTTPException(
        status_code=401,
        detail="登录已失效，请重新登录",
        headers={"WWW-Authenticate": "Bearer"},
    )

    try:
        payload = jwt.decode(token, _secret(), algorithms=["HS256"])
    except jwt.PyJWTError:
        raise credentials_error

    user_id = payload.get("sub")
    if user_id is None:
        raise credentials_error

    user = db.get(User, int(user_id))
    if user is None:
        raise credentials_error

    return user


@router.get("/me", response_model=UserResponse)
def read_me(current_user: User = Depends(get_current_user)):
    """我是谁。也是 get_current_user 能不能用的验收口。"""
    return current_user