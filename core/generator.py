from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Iterator, List, Optional

from loguru import logger
from openai import OpenAI

from config.settings import settings
from models.schemas import ChatMessage, RAGResponse, RetrievedChunk, SourceReference


SYSTEM_PROMPT = """你是一个准确的知识库助手。请遵循以下规则：
1. 优先基于提供的参考资料回答问题，并在回答中使用 [1], [2] 等标注引用来源
2. 如果参考资料中没有相关信息，可以结合自身知识进行回答，但需明确说明该部分回答来自通用知识而非知识库
3. 保持客观，不编造信息
4. 如果资料中部分信息相关但不完整，说明哪些部分有据可查，哪些不确定
5. 如果用户的问题涉及之前对话中的内容，请结合对话历史进行回答"""


class Generator:
    def __init__(self, llm_client: OpenAI):
        self.llm_client = llm_client

    def generate(self, query: str, chunks: List[RetrievedChunk],
                 history: Optional[List[ChatMessage]] = None,
                 summary: Optional[str] = None) -> RAGResponse:
        if not chunks:
            return RAGResponse(
                answer="根据现有资料无法回答此问题，未找到相关内容。",
                sources=[],
                query=query,
                retrieved_count=0,
            )

        context = self._build_context(chunks)
        prompt = self._build_prompt(query, context)
        messages = self._build_messages(prompt, history, summary)

        try:
            response = self.llm_client.chat.completions.create(
                model=settings.LLM_MODEL,
                messages=messages,
                temperature=settings.LLM_TEMPERATURE,
                max_tokens=2000,
            )
            answer = response.choices[0].message.content.strip()
        except Exception as e:
            logger.error(f"LLM 生成失败: {e}")
            answer = f"生成回答时出错: {e}"

        sources = self._filter_cited_sources(answer, self._extract_sources(chunks))
        return RAGResponse(
            answer=answer,
            sources=sources,
            query=query,
            retrieved_count=len(chunks),
        )

    def stream_generate(self, query: str, chunks: List[RetrievedChunk],
                        history: Optional[List[ChatMessage]] = None,
                        summary: Optional[str] = None) -> Iterator[str]:
        if not chunks:
            yield "根据现有资料无法回答此问题，未找到相关内容。"
            yield "__SOURCES__" + json.dumps([], ensure_ascii=False)
            return

        context = self._build_context(chunks)
        prompt = self._build_prompt(query, context)
        messages = self._build_messages(prompt, history, summary)

        full_answer: list[str] = []
        try:
            stream = self.llm_client.chat.completions.create(
                model=settings.LLM_MODEL,
                messages=messages,
                temperature=settings.LLM_TEMPERATURE,
                max_tokens=2000,
                stream=True,
            )
            for chunk in stream:
                if not chunk.choices:
                    continue
                delta = chunk.choices[0].delta
                if delta.content:
                    full_answer.append(delta.content)
                    yield delta.content
        except Exception as e:
            logger.error(f"LLM 流式生成失败: {e}")
            yield f"生成回答时出错: {e}"

        sources = self._filter_cited_sources("".join(full_answer), self._extract_sources(chunks))
        yield "__SOURCES__" + json.dumps(
            [s.model_dump() for s in sources], ensure_ascii=False
        )

    def _build_messages(self, prompt: str,
                        history: Optional[List[ChatMessage]] = None,
                        summary: Optional[str] = None) -> List[dict]:
        messages = [{"role": "system", "content": SYSTEM_PROMPT}]
        if summary:
            messages.append({
                "role": "system",
                "content": f"以下是之前对话的摘要，供参考：\n{summary}",
            })
        if history:
            for msg in history:
                messages.append({"role": msg.role, "content": msg.content})
        messages.append({"role": "user", "content": prompt})
        return messages

    def _build_context(self, chunks: List[RetrievedChunk]) -> str:
        parts = []
        for i, rc in enumerate(chunks, 1):
            source_info = Path(rc.chunk.source).name
            if rc.chunk.metadata.get("page_number"):
                source_info += f" (第{rc.chunk.metadata['page_number']}页)"
            if rc.chunk.metadata.get("section_header"):
                source_info += f" [{rc.chunk.metadata['section_header']}]"
            parts.append(f"[{i}] 来源: {source_info}\n内容: {rc.chunk.content}")
        return "\n\n---\n\n".join(parts)

    def _build_prompt(self, query: str, context: str) -> str:
        return f"""请基于以下参考资料回答问题。

## 参考资料

{context}

## 用户问题

{query}

请在回答中使用 [1], [2] 等标注引用来源。如果资料不足以回答问题，请明确说明。"""

    def _extract_sources(self, chunks: List[RetrievedChunk]) -> List[SourceReference]:
        sources = []
        for rc in chunks:
            sources.append(SourceReference(
                source=rc.chunk.source,
                doc_type=rc.chunk.doc_type,
                page_number=rc.chunk.metadata.get("page_number"),
                section_header=rc.chunk.metadata.get("section_header"),
                chunk_index=rc.chunk.chunk_index,
                score=rc.rerank_score if rc.rerank_score is not None else rc.score,
            ))
        return sources

    def _filter_cited_sources(self, answer: str, sources: List[SourceReference]) -> List[SourceReference]:
        cited = {int(m) for m in re.findall(r'\[(\d+)\]', answer)}
        if not cited:
            return []
        return [
            s for i, s in enumerate(sources, 1)
            if i in cited and s.score >= 0.35
        ]
