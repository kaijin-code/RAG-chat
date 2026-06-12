from __future__ import annotations

import json
import re
from typing import List, Optional

from loguru import logger
from openai import OpenAI

from config.settings import settings
from core.embedder import Embedder
from core.vectorstore import VectorStore
from models.schemas import ChatMessage, RetrievedChunk


class Retriever:
    def __init__(self, embedder: Embedder, vectorstore: VectorStore, llm_client: OpenAI):
        self.embedder = embedder
        self.vectorstore = vectorstore
        self.llm_client = llm_client

    def retrieve(self, query: str, top_k: Optional[int] = None, history: Optional[List[ChatMessage]] = None) -> List[RetrievedChunk]:
        top_k = top_k or settings.TOP_K
        queries = [query]

        if settings.ENABLE_QUERY_REWRITE:
            rewritten = self._rewrite_query(query, history=history)
            queries.extend(rewritten)

        all_results: list[RetrievedChunk] = []
        seen_ids: set[str] = set()

        for q in queries:
            embedding = self.embedder.embed_query(q)
            results = self.vectorstore.query(embedding, top_k=top_k)
            for r in results:
                chunk_id = f"{r.chunk.source}::{r.chunk.chunk_index}"
                if chunk_id not in seen_ids:
                    seen_ids.add(chunk_id)
                    all_results.append(r)

        all_results = self._rerank(query, all_results)
        return all_results[:settings.RERANK_TOP_N]

    def _rewrite_query(self, query: str, history: Optional[List[ChatMessage]] = None) -> List[str]:
        prompt = (
            "你是一个查询改写助手。分析用户问题，生成2个优化查询以提高检索效果。\n"
            "要求：\n"
            "1. 保持原始查询的核心意图\n"
            "2. 使用不同的表述方式和关键词\n"
        )

        if history:
            context_lines = []
            for msg in history[-6:]:
                label = "用户" if msg.role == "user" else "助手"
                context_lines.append(f"{label}: {msg.content[:200]}")
            history_text = "\n".join(context_lines)
            prompt += (
                '3. 如果用户问题包含代词（如"它"、"这个"、"那个"）或是追问，请结合对话历史将其改写为完整独立的查询\n'
                f"\n## 对话历史\n{history_text}\n"
            )

        prompt += (
            "仅返回JSON格式，不要其他内容\n\n"
            f"用户问题: {query}\n\n"
            '返回格式: {"queries": ["查询1", "查询2"]}'
        )
        try:
            response = self.llm_client.chat.completions.create(
                model=settings.LLM_MODEL,
                messages=[{"role": "user", "content": prompt}],
                temperature=0.1,
                max_tokens=200,
            )
            content = response.choices[0].message.content.strip()
            logger.debug(f"跳过不支持的文件: {content}")
            content = re.sub(r'^```json\s*', '', content)
            content = re.sub(r'\s*```$', '', content)
            data = json.loads(content)
            queries = data.get("queries", [])
            logger.debug(f"查询改写: {query} -> {queries}")
            return queries[:2]
        except Exception as e:
            logger.warning(f"查询改写失败: {e}")
            return []

    def _rerank(self, query: str, chunks: List[RetrievedChunk]) -> List[RetrievedChunk]:
        if not chunks:
            return chunks

        query_keywords = self._extract_keywords(query)

        for rc in chunks:
            keyword_score = self._keyword_coverage_score(query_keywords, rc.chunk.content)
            rc.rerank_score = 0.7 * rc.score + 0.3 * keyword_score

        chunks.sort(key=lambda x: x.rerank_score or x.score, reverse=True)
        return chunks

    def _extract_keywords(self, text: str) -> list[str]:
        words = re.findall(r'[\u4e00-\u9fff]+|[a-zA-Z]{2,}', text.lower())
        return [w for w in words if len(w) >= 2]

    def _keyword_coverage_score(self, keywords: list[str], text: str) -> float:
        if not keywords:
            return 0.0
        text_lower = text.lower()
        hits = sum(1 for kw in keywords if kw in text_lower)
        return hits / len(keywords)
