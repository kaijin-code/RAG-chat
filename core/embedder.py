from __future__ import annotations

import time
from typing import List

from loguru import logger
from openai import OpenAI

from config.settings import settings


class Embedder:
    def __init__(self):
        self.client = OpenAI(
            api_key=settings.DASHSCOPE_API_KEY,
            base_url=settings.DASHSCOPE_BASE_URL,
        )
        self.model = settings.EMBEDDING_MODEL
        self.batch_size = 25

    def embed_texts(self, texts: List[str]) -> List[List[float]]:
        all_embeddings: List[List[float]] = []
        for i in range(0, len(texts), self.batch_size):
            batch = texts[i:i + self.batch_size]
            batch_embeddings = self._embed_batch(batch)
            all_embeddings.extend(batch_embeddings)
            if i + self.batch_size < len(texts):
                time.sleep(0.3)
            logger.debug(f"Embedding 进度: {min(i + self.batch_size, len(texts))}/{len(texts)}")
        return all_embeddings

    def embed_query(self, text: str) -> List[float]:
        response = self.client.embeddings.create(
            model=self.model,
            input=[text],
        )
        return response.data[0].embedding

    def _embed_batch(self, texts: List[str]) -> List[List[float]]:
        for attempt in range(3):
            try:
                response = self.client.embeddings.create(
                    model=self.model,
                    input=texts,
                )
                return [item.embedding for item in response.data]
            except Exception as e:
                if attempt < 2:
                    wait = (attempt + 1) * 2
                    logger.warning(f"Embedding 请求失败 (尝试 {attempt + 1}/3): {e}, {wait}s 后重试")
                    time.sleep(wait)
                else:
                    raise
