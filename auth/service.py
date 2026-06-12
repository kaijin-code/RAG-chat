from fastapi import HTTPException, status

from auth.database import create_user, get_user_by_email, get_user_by_id, get_user_by_username
from auth.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_password,
    verify_password,
)


def _token_pair(user: dict) -> dict:
    return {
        "access_token": create_access_token(user["id"], user["username"]),
        "refresh_token": create_refresh_token(user["id"]),
        "token_type": "bearer",
    }


async def register_user(db, username: str, email: str | None, password: str) -> dict:
    existing = await get_user_by_username(db, username)
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="用户名已存在",
        )
    if email:
        existing_email = await get_user_by_email(db, email)
        if existing_email:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="邮箱已被注册",
            )
    hashed = hash_password(password)
    user = await create_user(db, username, email, hashed)
    tokens = _token_pair(user)
    return {
        "user": {
            "id": user["id"],
            "username": user["username"],
            "email": user["email"],
        },
        **tokens,
    }


async def authenticate_user(db, username: str, password: str) -> dict:
    user = await get_user_by_username(db, username)
    if not user or not verify_password(password, user["hashed_password"]):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="用户名或密码错误",
        )
    if not user["is_active"]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="账户已被禁用",
        )
    return _token_pair(user)


async def refresh_tokens(db, refresh_token_str: str) -> dict:
    payload = decode_token(refresh_token_str)
    if not payload or payload.get("type") != "refresh":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="无效的刷新令牌",
        )
    user = await get_user_by_id(db, payload["sub"])
    if not user or not user["is_active"]:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="用户不存在或已被禁用",
        )
    return _token_pair(user)
