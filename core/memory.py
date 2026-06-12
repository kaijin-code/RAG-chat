from __future__ import annotations

import json
import time
import uuid
from typing import List, Optional

import redis
from loguru import logger
from openai import OpenAI

from config.settings import settings
from models.schemas import ChatMessage, ConversationDetail, ConversationMeta

_PREFIX_BASE = "rag:user:"
_CONV_SEG = ":conv:"

SUMMARIZE_PROMPT = """你是一个对话摘要助手。请根据以下对话历史生成一份简洁的摘要，保留关键信息点、用户意图和重要结论。

{existing_section}

## 新增对话内容
{new_turns}

请生成更新后的摘要，要求：
1. 保留重要的上下文和结论
2. 省略重复或无关紧要的细节
3. 用中文撰写
4. 控制在300字以内"""


def create_redis_client() -> redis.Redis:
    return redis.Redis.from_url(
        settings.REDIS_URL,
        password=settings.REDIS_PASSWORD or None,
        decode_responses=True,
        protocol=2,
    )


class ConversationStore:
    def __init__(self, redis_client: redis.Redis, llm_client: OpenAI):
        self.redis = redis_client
        self.llm_client = llm_client

    def _prefix(self, user_id: str) -> str:
        return f"{_PREFIX_BASE}{user_id}{_CONV_SEG}"

    def _index_key(self, user_id: str) -> str:
        return f"{_PREFIX_BASE}{user_id}{_CONV_SEG}index"

    def _meta_key(self, user_id: str, conv_id: str) -> str:
        return f"{self._prefix(user_id)}{conv_id}:meta"

    def _messages_key(self, user_id: str, conv_id: str) -> str:
        return f"{self._prefix(user_id)}{conv_id}:messages"

    def _summary_key(self, user_id: str, conv_id: str) -> str:
        return f"{self._prefix(user_id)}{conv_id}:summary"

    def create_conversation(self, user_id: str, title: Optional[str] = None) -> str:
        conv_id = str(uuid.uuid4())
        now = time.time()
        self.redis.hset(self._meta_key(user_id, conv_id), mapping={
            "id": conv_id,
            "user_id": user_id,
            "title": title or "新对话",
            "created_at": str(now),
            "updated_at": str(now),
            "turn_count": "0",
        })
        self.redis.zadd(self._index_key(user_id), {conv_id: now})
        return conv_id

    def list_conversations(self, user_id: str) -> List[ConversationMeta]:
        conv_ids = self.redis.zrevrange(self._index_key(user_id), 0, -1)
        result = []
        for cid in conv_ids:
            meta = self.redis.hgetall(self._meta_key(user_id, cid))
            if not meta:
                continue
            result.append(ConversationMeta(
                id=meta["id"],
                title=meta["title"],
                created_at=float(meta["created_at"]),
                updated_at=float(meta["updated_at"]),
                turn_count=int(meta["turn_count"]),
            ))
        return result

    def get_conversation(self, user_id: str, conv_id: str) -> ConversationDetail:
        meta = self.redis.hgetall(self._meta_key(user_id, conv_id))
        if not meta:
            raise ValueError(f"会话不存在: {conv_id}")

        raw_messages = self.redis.lrange(self._messages_key(user_id, conv_id), 0, -1)
        messages = [ChatMessage(**json.loads(m)) for m in raw_messages]
        summary = self.redis.get(self._summary_key(user_id, conv_id))

        return ConversationDetail(
            id=meta["id"],
            title=meta["title"],
            created_at=float(meta["created_at"]),
            updated_at=float(meta["updated_at"]),
            turn_count=int(meta["turn_count"]),
            messages=messages,
            summary=summary,
        )

    def delete_conversation(self, user_id: str, conv_id: str) -> None:
        self.redis.delete(
            self._meta_key(user_id, conv_id),
            self._messages_key(user_id, conv_id),
            self._summary_key(user_id, conv_id),
        )
        self.redis.zrem(self._index_key(user_id), conv_id)

    def add_turn(self, user_id: str, conv_id: str, user_msg: ChatMessage, assistant_msg: ChatMessage) -> None:
        msg_key = self._messages_key(user_id, conv_id)
        self.redis.rpush(msg_key, user_msg.model_dump_json())
        self.redis.rpush(msg_key, assistant_msg.model_dump_json())

        now = time.time()
        turn_count = self.redis.hincrby(self._meta_key(user_id, conv_id), "turn_count", 1)
        self.redis.hset(self._meta_key(user_id, conv_id), "updated_at", str(now))
        self.redis.zadd(self._index_key(user_id), {conv_id: now})

        if settings.ENABLE_LONG_TERM_MEMORY:
            self._maybe_summarize(user_id, conv_id, turn_count)

    def get_recent_turns(self, user_id: str, conv_id: str, max_turns: int = 5) -> List[ChatMessage]:
        count = max_turns * 2
        raw = self.redis.lrange(self._messages_key(user_id, conv_id), -count, -1)
        return [ChatMessage(**json.loads(m)) for m in raw]

    def get_summary(self, user_id: str, conv_id: str) -> Optional[str]:
        return self.redis.get(self._summary_key(user_id, conv_id))

    def _maybe_summarize(self, user_id: str, conv_id: str, turn_count: int) -> None:
        max_turns = settings.MAX_HISTORY_TURNS
        if turn_count <= max_turns:
            return

        excess = turn_count - max_turns
        msg_key = self._messages_key(user_id, conv_id)
        raw_excess = self.redis.lrange(msg_key, 0, excess * 2 - 1)
        excess_messages = [ChatMessage(**json.loads(m)) for m in raw_excess]

        existing_summary = self.redis.get(self._summary_key(user_id, conv_id)) or ""
        new_summary = self._summarize_via_llm(excess_messages, existing_summary)

        self.redis.set(self._summary_key(user_id, conv_id), new_summary)
        self.redis.ltrim(msg_key, excess * 2, -1)
        self.redis.hset(self._meta_key(user_id, conv_id), "turn_count", str(max_turns))

    def _summarize_via_llm(self, messages: List[ChatMessage], existing_summary: str) -> str:
        existing_section = ""
        if existing_summary:
            existing_section = f"## 已有摘要\n{existing_summary}"

        turns_text = []
        for msg in messages:
            label = "用户" if msg.role == "user" else "助手"
            turns_text.append(f"{label}: {msg.content[:300]}")
        new_turns = "\n".join(turns_text)

        prompt = SUMMARIZE_PROMPT.format(
            existing_section=existing_section,
            new_turns=new_turns,
        )

        try:
            response = self.llm_client.chat.completions.create(
                model=settings.LLM_MODEL,
                messages=[{"role": "user", "content": prompt}],
                temperature=0.1,
                max_tokens=settings.SUMMARY_MAX_TOKENS,
            )
            return response.choices[0].message.content.strip()
        except Exception as e:
            logger.error(f"对话摘要生成失败: {e}")
            return existing_summary
