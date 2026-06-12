from __future__ import annotations

import hashlib
from typing import Any, Dict, List, Optional

import chromadb
from loguru import logger

from config.settings import settings
from models.schemas import Chunk, RetrievedChunk


class VectorStore:
    def __init__(self):
        self.client = chromadb.PersistentClient(path=settings.CHROMA_PERSIST_DIR)
        self.collection = self.client.get_or_create_collection(
            name=settings.CHROMA_COLLECTION,
            metadata={"hnsw:space": "cosine"},
        )

    def add_chunks(self, chunks: List[Chunk], embeddings: List[List[float]]):
        if not chunks:
            return
        ids: list[str] = []
        documents: list[str] = []
        metadatas: list[dict] = []

        source_hash = self._source_hash(chunks[0].source)
        existing = self.collection.get(ids=[f"{source_hash}::{c.chunk_index}" for c in chunks])
        existing_ids = set(existing["ids"]) if existing["ids"] else set()

        for chunk, embedding in zip(chunks, embeddings):
            chunk_id = f"{source_hash}::{chunk.chunk_index}"
            ids.append(chunk_id)
            documents.append(chunk.content)
            meta = {
                "source": chunk.source,
                "doc_type": chunk.doc_type,
                "chunk_index": chunk.chunk_index,
            }
            if chunk.metadata.get("page_number") is not None:
                meta["page_number"] = chunk.metadata["page_number"]
            if chunk.metadata.get("section_header"):
                meta["section_header"] = chunk.metadata["section_header"]
            metadatas.append(meta)

        self.collection.upsert(
            ids=ids,
            documents=documents,
            embeddings=embeddings,
            metadatas=metadatas,
        )
        logger.info(f"已存储 {len(ids)} 个文本块 (来源: {chunks[0].source})")

    def query(
        self,
        embedding: List[float],
        top_k: int = 5,
        where: Optional[Dict] = None,
    ) -> List[RetrievedChunk]:
        kwargs: dict[str, Any] = {
            "query_embeddings": [embedding],
            "n_results": top_k,
            "include": ["documents", "metadatas", "distances"],
        }
        if where:
            kwargs["where"] = where

        results = self.collection.query(**kwargs)
        retrieved: List[RetrievedChunk] = []

        if not results["ids"] or not results["ids"][0]:
            return retrieved

        for i, doc_id in enumerate(results["ids"][0]):
            distance = results["distances"][0][i]
            score = 1.0 - distance
            meta = results["metadatas"][0][i] if results["metadatas"] else {}
            content = results["documents"][0][i] if results["documents"] else ""

            chunk = Chunk(
                content=content,
                source=meta.get("source", ""),
                doc_type=meta.get("doc_type", ""),
                chunk_index=meta.get("chunk_index", 0),
                metadata=meta,
            )
            retrieved.append(RetrievedChunk(chunk=chunk, score=score))

        return retrieved

    def list_documents(self) -> List[Dict]:
        all_data = self.collection.get(include=["metadatas"])
        if not all_data["ids"]:
            return []

        doc_map: dict[str, dict] = {}
        for meta in all_data["metadatas"]:
            source = meta.get("source", "unknown")
            if source not in doc_map:
                doc_map[source] = {
                    "source": source,
                    "doc_type": meta.get("doc_type", ""),
                    "chunks": 0,
                }
            doc_map[source]["chunks"] += 1

        return sorted(doc_map.values(), key=lambda x: x["source"])

    def delete_document(self, source: str):
        source_hash = self._source_hash(source)
        all_data = self.collection.get(include=["metadatas"])
        ids_to_delete = [
            doc_id for doc_id, meta in zip(all_data["ids"], all_data["metadatas"])
            if meta.get("source") == source
        ]
        if ids_to_delete:
            self.collection.delete(ids=ids_to_delete)
            logger.info(f"已删除文档: {source} ({len(ids_to_delete)} 个文本块)")
        else:
            logger.warning(f"未找到文档: {source}")

    def get_stats(self) -> Dict:
        count = self.collection.count()
        docs = self.list_documents()
        return {
            "total_chunks": count,
            "total_documents": len(docs),
            "collection": settings.CHROMA_COLLECTION,
            "persist_dir": settings.CHROMA_PERSIST_DIR,
        }

    @staticmethod
    def _source_hash(source: str) -> str:
        return hashlib.md5(source.encode()).hexdigest()[:8]
