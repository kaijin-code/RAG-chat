from __future__ import annotations

import os
import re
from pathlib import Path
from typing import List, Optional

import chardet
import fitz
import markdown
from bs4 import BeautifulSoup
from loguru import logger

from models.schemas import Document


class DocumentLoader:
    SUPPORTED_EXTENSIONS = {".pdf", ".md", ".markdown", ".txt", ".text"}

    def load(self, path: str) -> List[Document]:
        p = Path(path)
        if p.is_dir():
            return self.load_directory(path)
        if p.is_file():
            return [self._load_file(path)]
        raise FileNotFoundError(f"路径不存在: {path}")

    def load_directory(self, dir_path: str) -> List[Document]:
        documents: List[Document] = []
        p = Path(dir_path)
        for root, _, files in os.walk(p):
            for fname in sorted(files):
                fpath = os.path.join(root, fname)
                ext = Path(fname).suffix.lower()
                if ext in self.SUPPORTED_EXTENSIONS:
                    try:
                        doc = self._load_file(fpath)
                        documents.append(doc)
                        logger.info(f"已加载: {fname} ({doc.doc_type})")
                    except Exception as e:
                        logger.warning(f"加载失败: {fname} - {e}")
                else:
                    logger.debug(f"跳过不支持的文件: {fname}")
        return documents

    def _load_file(self, path: str) -> Document:
        ext = Path(path).suffix.lower()
        if ext == ".pdf":
            return self._load_pdf(path)
        if ext in (".md", ".markdown"):
            return self._load_markdown(path)
        if ext in (".txt", ".text"):
            return self._load_txt(path)
        raise ValueError(f"不支持的文件类型: {ext}")

    def _load_pdf(self, path: str) -> Document:
        doc = fitz.open(path)
        pages_text: list[tuple[int, str]] = []
        for page_num, page in enumerate(doc, 1):
            text = page.get_text("text").strip()
            if text:
                pages_text.append((page_num, text))
        doc.close()

        if not pages_text:
            logger.warning(f"PDF 无文本内容（可能是扫描版）: {path}")
            return Document(content="", source=path, doc_type="pdf",
                            metadata={"pages": 0, "warning": "扫描版PDF无文本"})

        full_text = "\n\n".join(text for _, text in pages_text)
        page_map: dict[int, int] = {}
        offset = 0
        for page_num, text in pages_text:
            page_map[offset] = page_num
            offset += len(text) + 4

        return Document(
            content=full_text,
            source=path,
            doc_type="pdf",
            metadata={"pages": len(pages_text), "page_map": page_map},
        )

    def _load_markdown(self, path: str) -> Document:
        text = self._read_text_file(path)
        headings = self._extract_headings(text)
        return Document(
            content=text,
            source=path,
            doc_type="markdown",
            metadata={"headings": headings},
        )

    def _load_txt(self, path: str) -> Document:
        text = self._read_text_file(path)
        return Document(content=text, source=path, doc_type="txt")

    def _read_text_file(self, path: str) -> str:
        raw = Path(path).read_bytes()
        detected = chardet.detect(raw)
        encoding = detected.get("encoding", "utf-8") or "utf-8"
        try:
            return raw.decode(encoding)
        except (UnicodeDecodeError, LookupError):
            for enc in ("utf-8", "gbk", "gb2312", "latin-1"):
                try:
                    return raw.decode(enc)
                except UnicodeDecodeError:
                    continue
        return raw.decode("utf-8", errors="replace")

    def _extract_headings(self, text: str) -> list[dict]:
        headings = []
        for match in re.finditer(r'^(#{1,6})\s+(.+)$', text, re.MULTILINE):
            headings.append({
                "level": len(match.group(1)),
                "text": match.group(2).strip(),
                "position": match.start(),
            })
        return headings
