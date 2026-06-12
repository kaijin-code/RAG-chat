from __future__ import annotations

import json
from pathlib import Path
from typing import Dict, Iterator, List, Optional, Tuple

from loguru import logger
from openai import OpenAI

from config.settings import settings
from core.chunker import ChunkerFactory
from core.embedder import Embedder
from core.generator import Generator
from core.loader import DocumentLoader
from core.memory import ConversationStore, create_redis_client
from core.retriever import Retriever
from core.vectorstore import VectorStore
from models.schemas import ChatMessage, ConversationDetail, ConversationMeta, IngestResult, RAGResponse


class RAGPipeline:
    def __init__(self):
        self.loader = DocumentLoader()
        self.chunker_factory = ChunkerFactory()
        self.embedder = Embedder()
        self.vectorstore = VectorStore()
        self.llm_client = OpenAI(
            api_key=settings.DASHSCOPE_API_KEY,
            base_url=settings.DASHSCOPE_BASE_URL,
        )
        self.retriever = Retriever(self.embedder, self.vectorstore, self.llm_client)
        self.generator = Generator(self.llm_client)

        self.memory: Optional[ConversationStore] = None
        if settings.ENABLE_MEMORY:
            try:
                redis_client = create_redis_client()
                redis_client.ping()
                self.memory = ConversationStore(redis_client, self.llm_client)
            except Exception as e:
                logger.warning(f"Redis 连接失败，记忆功能已禁用: {e}")

    def ingest(self, path: str) -> IngestResult:
        p = Path(path)
        if p.is_file():
            documents = self.loader.load(path)
        elif p.is_dir():
            documents = self.loader.load_directory(path)
        else:
            raise FileNotFoundError(f"路径不存在: {path}")

        if not documents:
            return IngestResult(files=0, chunks=0, errors=["未找到支持的文档"])

        all_chunks = []
        errors: list[str] = []
        for doc in documents:
            if not doc.content.strip():
                errors.append(f"{doc.source}: 文档无文本内容")
                continue
            try:
                chunker = self.chunker_factory.get_chunker(doc.doc_type)
                chunks = chunker.chunk(doc)
                all_chunks.extend(chunks)
            except Exception as e:
                errors.append(f"{doc.source}: 分块失败 - {e}")

        if not all_chunks:
            return IngestResult(files=len(documents), chunks=0, errors=errors)

        try:
            texts = [c.content for c in all_chunks]
            embeddings = self.embedder.embed_texts(texts)

            by_source: dict[str, list] = {}
            for chunk, emb in zip(all_chunks, embeddings):
                by_source.setdefault(chunk.source, {"chunks": [], "embeddings": []})
                by_source[chunk.source]["chunks"].append(chunk)
                by_source[chunk.source]["embeddings"].append(emb)

            for source, data in by_source.items():
                self.vectorstore.add_chunks(data["chunks"], data["embeddings"])

        except Exception as e:
            errors.append(f"Embedding/存储失败: {e}")

        return IngestResult(
            files=len(documents),
            chunks=len(all_chunks),
            errors=errors,
        )

    def query(self, question: str, conversation_id: Optional[str] = None, user_id: str = "") -> RAGResponse:
        history, summary, conv_id = self._prepare_context(question, conversation_id, user_id)
        chunks = self.retriever.retrieve(question, history=history)
        response = self.generator.generate(question, chunks, history=history, summary=summary)

        if self.memory and conv_id:
            self.memory.add_turn(
                user_id,
                conv_id,
                ChatMessage(role="user", content=question),
                ChatMessage(role="assistant", content=response.answer, sources=response.sources),
            )
        return response

    def stream_query(self, question: str, conversation_id: Optional[str] = None, user_id: str = "") -> Iterator[str]:
        history, summary, conv_id = self._prepare_context(question, conversation_id, user_id)
        chunks = self.retriever.retrieve(question, history=history)

        yield "__META__" + json.dumps({"conversation_id": conv_id}, ensure_ascii=False)

        full_answer: list[str] = []
        sources_json = "[]"
        for token in self.generator.stream_generate(question, chunks, history=history, summary=summary):
            if isinstance(token, str) and token.startswith("__SOURCES__"):
                sources_json = token[len("__SOURCES__"):]
            else:
                full_answer.append(token)
            yield token

        if self.memory and conv_id:
            sources = json.loads(sources_json)
            self.memory.add_turn(
                user_id,
                conv_id,
                ChatMessage(role="user", content=question),
                ChatMessage(role="assistant", content="".join(full_answer)),
            )

    def _prepare_context(
        self,
        question: str,
        conversation_id: Optional[str],
        user_id: str,
    ) -> Tuple[Optional[List[ChatMessage]], Optional[str], str]:
        if not self.memory:
            return None, None, ""

        if conversation_id is None:
            title = question[:30] + ("..." if len(question) > 30 else "")
            conversation_id = self.memory.create_conversation(user_id, title=title)
            return None, None, conversation_id

        history = self.memory.get_recent_turns(user_id, conversation_id, max_turns=settings.MAX_HISTORY_TURNS)
        summary = self.memory.get_summary(user_id, conversation_id)
        return history, summary, conversation_id

    def create_conversation(self, user_id: str, title: Optional[str] = None) -> str:
        if not self.memory:
            raise RuntimeError("记忆功能未启用")
        return self.memory.create_conversation(user_id, title)

    def list_conversations(self, user_id: str) -> List[ConversationMeta]:
        if not self.memory:
            return []
        return self.memory.list_conversations(user_id)

    def get_conversation(self, user_id: str, conv_id: str) -> ConversationDetail:
        if not self.memory:
            raise RuntimeError("记忆功能未启用")
        return self.memory.get_conversation(user_id, conv_id)

    def delete_conversation(self, user_id: str, conv_id: str) -> None:
        if not self.memory:
            raise RuntimeError("记忆功能未启用")
        self.memory.delete_conversation(user_id, conv_id)

    def list_documents(self) -> List[Dict]:
        return self.vectorstore.list_documents()

    def delete_document(self, source: str):
        self.vectorstore.delete_document(source)

    def get_stats(self) -> Dict:
        return self.vectorstore.get_stats()
