"""
迁移脚本：将旧的全局对话数据迁移到用户隔离的新 Redis key 结构。

旧 key: rag:conv:{uuid}:meta / messages / summary, rag:conv:index
新 key: rag:user:{user_id}:conv:{uuid}:meta / messages / summary, rag:user:{user_id}:conv:index

用法:
    python scripts/migrate_conversations.py --admin-username admin --admin-password changeme123
"""

import argparse
import asyncio
import json
import os
import sys
import uuid

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import redis

from auth.database import create_user, get_user_by_username, init_db
from auth.security import hash_password
from config.settings import settings


OLD_PREFIX = "rag:conv:"
OLD_INDEX_KEY = "rag:conv:index"


async def get_or_create_admin(username: str, password: str) -> str:
    await init_db()

    import aiosqlite
    async with aiosqlite.connect(settings.AUTH_DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        existing = await get_user_by_username(db, username)
        if existing:
            print(f"管理员用户 '{username}' 已存在 (id={existing['id']})")
            return existing["id"]

        user = await create_user(db, username, None, hash_password(password))
        print(f"已创建管理员用户 '{username}' (id={user['id']})")
        return user["id"]


def migrate(user_id: str):
    r = redis.Redis.from_url(
        settings.REDIS_URL,
        password=settings.REDIS_PASSWORD or None,
        decode_responses=True,
        protocol=2,
    )

    try:
        r.ping()
    except Exception as e:
        print(f"Redis 连接失败: {e}")
        return

    old_conv_ids = r.zrevrange(OLD_INDEX_KEY, 0, -1)
    if not old_conv_ids:
        print("未找到旧的对话数据，无需迁移。")
        return

    print(f"发现 {len(old_conv_ids)} 个旧对话，开始迁移到用户 {user_id} ...")

    new_prefix = f"rag:user:{user_id}:conv:"
    new_index_key = f"rag:user:{user_id}:conv:index"
    migrated = 0

    for conv_id in old_conv_ids:
        old_meta = f"{OLD_PREFIX}{conv_id}:meta"
        old_messages = f"{OLD_PREFIX}{conv_id}:messages"
        old_summary = f"{OLD_PREFIX}{conv_id}:summary"

        meta_data = r.hgetall(old_meta)
        if not meta_data:
            print(f"  跳过 {conv_id}: meta 数据不存在")
            continue

        meta_data["user_id"] = user_id
        r.hset(f"{new_prefix}{conv_id}:meta", mapping=meta_data)

        score = r.zscore(OLD_INDEX_KEY, conv_id)
        if score is not None:
            r.zadd(new_index_key, {conv_id: score})

        if r.exists(old_messages):
            messages = r.lrange(old_messages, 0, -1)
            if messages:
                r.rpush(f"{new_prefix}{conv_id}:messages", *messages)

        summary = r.get(old_summary)
        if summary:
            r.set(f"{new_prefix}{conv_id}:summary", summary)

        r.delete(old_meta, old_messages, old_summary)
        migrated += 1
        print(f"  已迁移: {conv_id}")

    r.delete(OLD_INDEX_KEY)
    print(f"\n迁移完成: {migrated}/{len(old_conv_ids)} 个对话已迁移到用户 {user_id}")


def main():
    parser = argparse.ArgumentParser(description="迁移旧对话数据到用户隔离结构")
    parser.add_argument("--admin-username", default="admin", help="管理员用户名")
    parser.add_argument("--admin-password", default="changeme123", help="管理员密码")
    args = parser.parse_args()

    user_id = asyncio.run(get_or_create_admin(args.admin_username, args.admin_password))
    migrate(user_id)


if __name__ == "__main__":
    main()
