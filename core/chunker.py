from __future__ import annotations

import re
from typing import List

import tiktoken

from config.settings import settings
from models.schemas import Chunk, Document


def _get_encoder():
    try:
        return tiktoken.encoding_for_model("gpt-4o")
    except Exception:
        return tiktoken.get_encoding("cl100k_base")


_encoder = _get_encoder()


def _count_tokens(text: str) -> int:
    return len(_encoder.encode(text))


def _encode(text: str) -> list[int]:
    return _encoder.encode(text)


def _decode(tokens: list[int]) -> str:
    return _encoder.decode(tokens)


class ChunkerFactory:
    def get_chunker(self, doc_type: str):
        if doc_type == "markdown":
            return MarkdownChunker()
        return TextChunker()


class BaseChunker:
    chunk_size: int = settings.CHUNK_SIZE
    chunk_overlap: int = settings.CHUNK_OVERLAP
    min_chunk_size: int = settings.MIN_CHUNK_SIZE

    def _add_overlap(self, chunks_text: list[str]) -> list[str]:
        if self.chunk_overlap <= 0 or len(chunks_text) <= 1:
            return chunks_text
        result = [chunks_text[0]]
        for i in range(1, len(chunks_text)):
            prev_tokens = _encode(chunks_text[i - 1])
            overlap_tokens = prev_tokens[-self.chunk_overlap:]
            overlap_text = _decode(overlap_tokens)
            result.append(overlap_text + "\n" + chunks_text[i])
        return result


class MarkdownChunker(BaseChunker):
    def chunk(self, doc: Document) -> List[Chunk]:
        sections = self._split_by_heading(doc.content)
        raw_chunks: list[tuple[str, str]] = []
        for header_path, content in sections:
            if _count_tokens(content) <= self.chunk_size:
                raw_chunks.append((header_path, content))
            else:
                sub_parts = self._split_text_by_paragraphs(content)
                for part in sub_parts:
                    raw_chunks.append((header_path, part))

        texts = [c[1] for c in raw_chunks]
        headers = [c[0] for c in raw_chunks]
        texts, headers = self._add_overlap_with_headers(texts, headers)
        texts, headers = self._merge_small_with_headers(texts, headers)

        chunks: List[Chunk] = []
        for i, (text, header_path) in enumerate(zip(texts, headers)):
            if not text.strip():
                continue
            chunks.append(Chunk(
                content=text.strip(),
                source=doc.source,
                doc_type=doc.doc_type,
                chunk_index=i,
                metadata={"section_header": header_path},
            ))
        return chunks

    def _add_overlap_with_headers(self, texts: list[str], headers: list[str]) -> tuple[list[str], list[str]]:
        if self.chunk_overlap <= 0 or len(texts) <= 1:
            return texts, headers
        result = [texts[0]]
        for i in range(1, len(texts)):
            prev_tokens = _encode(texts[i - 1])
            overlap_tokens = prev_tokens[-self.chunk_overlap:]
            overlap_text = _decode(overlap_tokens)
            result.append(overlap_text + "\n" + texts[i])
        return result, headers

    def _merge_small_with_headers(self, texts: list[str], headers: list[str]) -> tuple[list[str], list[str]]:
        if len(texts) <= 1:
            return texts, headers
        merged_texts: list[str] = [texts[0]]
        merged_headers: list[str] = [headers[0]]
        for i in range(1, len(texts)):
            if _count_tokens(texts[i]) < self.min_chunk_size:
                merged_texts[-1] = merged_texts[-1] + "\n" + texts[i]
            else:
                merged_texts.append(texts[i])
                merged_headers.append(headers[i])
        return merged_texts, merged_headers

    def _split_by_heading(self, text: str) -> list[tuple[str, str]]:
        pattern = r'^(#{1,6})\s+(.+)$'
        lines = text.split('\n')
        sections: list[tuple[str, str]] = []
        current_header = ""
        current_content: list[str] = []
        header_stack: dict[int, str] = {}

        for line in lines:
            match = re.match(pattern, line)
            if match:
                if current_content:
                    sections.append((current_header, '\n'.join(current_content)))
                level = len(match.group(1))
                header_stack[level] = match.group(2).strip()
                header_stack = {k: v for k, v in header_stack.items() if k <= level}
                current_header = " > ".join(
                    header_stack[k] for k in sorted(header_stack.keys())
                )
                current_content = [line]
            else:
                current_content.append(line)

        if current_content:
            sections.append((current_header, '\n'.join(current_content)))
        return sections

    def _split_text_by_paragraphs(self, text: str) -> list[str]:
        paragraphs = re.split(r'\n\s*\n', text)
        result: list[str] = []
        current_tokens: list[int] = []
        current_parts: list[str] = []

        for para in paragraphs:
            para_tokens = _encode(para)
            if len(current_tokens) + len(para_tokens) > self.chunk_size:
                if current_parts:
                    result.append(_decode(current_tokens))
                if len(para_tokens) > self.chunk_size:
                    result.extend(self._split_by_sentences(para))
                    current_tokens = []
                    current_parts = []
                else:
                    current_tokens = para_tokens
                    current_parts = [para]
            else:
                current_tokens.extend(para_tokens)
                current_parts.append(para)

        if current_parts:
            result.append(_decode(current_tokens))
        return result

    def _split_by_sentences(self, text: str) -> list[str]:
        sentences = re.split(r'(?<=[。！？.!?])\s*', text)
        result: list[str] = []
        current_tokens: list[int] = []

        for sent in sentences:
            if not sent.strip():
                continue
            sent_tokens = _encode(sent)
            if len(current_tokens) + len(sent_tokens) > self.chunk_size:
                if current_tokens:
                    result.append(_decode(current_tokens))
                current_tokens = sent_tokens
            else:
                current_tokens.extend(sent_tokens)

        if current_tokens:
            result.append(_decode(current_tokens))
        return result


class TextChunker(BaseChunker):
    def chunk(self, doc: Document) -> List[Chunk]:
        page_map = doc.metadata.get("page_map", {})
        raw_chunks = self._split_to_chunks(doc.content)
        raw_chunks = self._add_overlap(raw_chunks)
        raw_chunks = self._merge_small(raw_chunks)

        chunks: List[Chunk] = []
        for i, text in enumerate(raw_chunks):
            if not text.strip():
                continue
            meta = {}
            if page_map:
                pos = doc.content.find(text)
                if pos >= 0:
                    page = self._find_page(pos, page_map)
                    meta["page_number"] = page
            chunks.append(Chunk(
                content=text.strip(),
                source=doc.source,
                doc_type=doc.doc_type,
                chunk_index=i,
                metadata=meta,
            ))
        return chunks

    def _split_to_chunks(self, text: str) -> list[str]:
        paragraphs = re.split(r'\n\s*\n', text)
        result: list[str] = []
        current_tokens: list[int] = []

        for para in paragraphs:
            if not para.strip():
                continue
            para_tokens = _encode(para)
            if len(current_tokens) + len(para_tokens) > self.chunk_size:
                if current_tokens:
                    result.append(_decode(current_tokens))
                if len(para_tokens) > self.chunk_size:
                    result.extend(self._split_by_sentences(para))
                    current_tokens = []
                else:
                    current_tokens = para_tokens
            else:
                current_tokens.extend(para_tokens)

        if current_tokens:
            result.append(_decode(current_tokens))
        return result

    def _split_by_sentences(self, text: str) -> list[str]:
        sentences = re.split(r'(?<=[。！？.!?])\s*', text)
        result: list[str] = []
        current_tokens: list[int] = []

        for sent in sentences:
            if not sent.strip():
                continue
            sent_tokens = _encode(sent)
            if len(current_tokens) + len(sent_tokens) > self.chunk_size:
                if current_tokens:
                    result.append(_decode(current_tokens))
                current_tokens = sent_tokens
            else:
                current_tokens.extend(sent_tokens)

        if current_tokens:
            result.append(_decode(current_tokens))
        return result

    def _merge_small(self, chunks: list[str]) -> list[str]:
        if len(chunks) <= 1:
            return chunks
        merged: list[str] = [chunks[0]]
        for i in range(1, len(chunks)):
            if _count_tokens(chunks[i]) < self.min_chunk_size:
                merged[-1] = merged[-1] + "\n" + chunks[i]
            else:
                merged.append(chunks[i])
        return merged

    def _find_page(self, char_pos: int, page_map: dict[int, int]) -> int:
        page = 1
        for offset, pg in sorted(page_map.items()):
            if char_pos >= offset:
                page = pg
            else:
                break
        return page
