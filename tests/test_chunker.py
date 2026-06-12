import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core.chunker import ChunkerFactory, MarkdownChunker, TextChunker, _count_tokens
from core.loader import DocumentLoader
from models.schemas import Document


def test_chunker_factory():
    factory = ChunkerFactory()
    assert isinstance(factory.get_chunker("markdown"), MarkdownChunker)
    assert isinstance(factory.get_chunker("txt"), TextChunker)
    assert isinstance(factory.get_chunker("pdf"), TextChunker)


def test_markdown_chunking():
    loader = DocumentLoader()
    docs = loader.load("data/python-rag-frameworks.md")
    factory = ChunkerFactory()
    chunker = factory.get_chunker("markdown")
    chunks = chunker.chunk(docs[0])
    assert len(chunks) > 0
    for chunk in chunks:
        assert chunk.source == docs[0].source
        assert chunk.doc_type == "markdown"
        assert len(chunk.content) > 0
        assert "section_header" in chunk.metadata


def test_markdown_heading_hierarchy():
    filler = " ".join(f"This is sentence number {i} in the paragraph for testing." for i in range(20))
    doc = Document(
        content=(
            f"# Title\n\n{filler}\n\n"
            f"## Section A\n\n{filler}\n\n"
            f"### Sub A1\n\n{filler}\n\n"
            f"## Section B\n\n{filler}"
        ),
        source="test.md",
        doc_type="markdown",
    )
    chunker = MarkdownChunker()
    chunks = chunker.chunk(doc)
    all_headers = " ".join(c.metadata.get("section_header", "") for c in chunks)
    assert "Title" in all_headers
    assert "Section A" in all_headers
    assert "Sub A1" in all_headers
    assert "Section B" in all_headers


def test_txt_chunking():
    loader = DocumentLoader()
    docs = loader.load("data/chromadb-guide.txt")
    factory = ChunkerFactory()
    chunker = factory.get_chunker("txt")
    chunks = chunker.chunk(docs[0])
    assert len(chunks) > 0
    for chunk in chunks:
        assert chunk.doc_type == "txt"
        assert len(chunk.content) > 0


def test_large_text_chunking():
    long_text = "\n\n".join(f"这是第{i}段的内容。" * 50 for i in range(20))
    doc = Document(content=long_text, source="large.txt", doc_type="txt")
    chunker = TextChunker()
    chunks = chunker.chunk(doc)
    assert len(chunks) > 1
    for chunk in chunks:
        token_count = _count_tokens(chunk.content)
        assert token_count <= chunker.chunk_size + chunker.chunk_overlap + 50


def test_empty_document():
    doc = Document(content="", source="empty.txt", doc_type="txt")
    chunker = TextChunker()
    chunks = chunker.chunk(doc)
    assert len(chunks) == 0


if __name__ == "__main__":
    test_chunker_factory()
    print("PASS: test_chunker_factory")
    test_markdown_chunking()
    print("PASS: test_markdown_chunking")
    test_markdown_heading_hierarchy()
    print("PASS: test_markdown_heading_hierarchy")
    test_txt_chunking()
    print("PASS: test_txt_chunking")
    test_large_text_chunking()
    print("PASS: test_large_text_chunking")
    test_empty_document()
    print("PASS: test_empty_document")
    print("\nAll chunker tests passed!")
