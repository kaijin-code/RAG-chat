import os
import time
import uuid

import aiosqlite

from config.settings import settings


async def get_db():
    os.makedirs(os.path.dirname(settings.AUTH_DB_PATH), exist_ok=True)
    db = await aiosqlite.connect(settings.AUTH_DB_PATH)
    db.row_factory = aiosqlite.Row
    try:
        yield db
        await db.commit()
    except Exception:
        await db.rollback()
        raise
    finally:
        await db.close()


async def init_db():
    os.makedirs(os.path.dirname(settings.AUTH_DB_PATH), exist_ok=True)
    async with aiosqlite.connect(settings.AUTH_DB_PATH) as db:
        await db.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id TEXT PRIMARY KEY,
                username TEXT UNIQUE NOT NULL,
                email TEXT UNIQUE,
                hashed_password TEXT NOT NULL,
                created_at REAL NOT NULL,
                is_active INTEGER NOT NULL DEFAULT 1
            )
        """)
        await db.commit()


async def get_user_by_username(db: aiosqlite.Connection, username: str) -> dict | None:
    async with db.execute(
        "SELECT id, username, email, hashed_password, created_at, is_active FROM users WHERE username = ?",
        (username,),
    ) as cursor:
        row = await cursor.fetchone()
        if row is None:
            return None
        return dict(row)


async def get_user_by_id(db: aiosqlite.Connection, user_id: str) -> dict | None:
    async with db.execute(
        "SELECT id, username, email, hashed_password, created_at, is_active FROM users WHERE id = ?",
        (user_id,),
    ) as cursor:
        row = await cursor.fetchone()
        if row is None:
            return None
        return dict(row)


async def get_user_by_email(db: aiosqlite.Connection, email: str) -> dict | None:
    async with db.execute(
        "SELECT id, username, email, hashed_password, created_at, is_active FROM users WHERE email = ?",
        (email,),
    ) as cursor:
        row = await cursor.fetchone()
        if row is None:
            return None
        return dict(row)


async def create_user(
    db: aiosqlite.Connection,
    username: str,
    email: str | None,
    hashed_password: str,
) -> dict:
    user_id = str(uuid.uuid4())
    now = time.time()
    await db.execute(
        "INSERT INTO users (id, username, email, hashed_password, created_at, is_active) VALUES (?, ?, ?, ?, ?, 1)",
        (user_id, username, email, hashed_password, now),
    )
    await db.commit()
    return {
        "id": user_id,
        "username": username,
        "email": email,
        "created_at": now,
        "is_active": 1,
    }
