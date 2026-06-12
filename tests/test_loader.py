import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core.loader import DocumentLoader
from models.schemas import Document


def test_load_markdown():
    loader = DocumentLoader()
    docs = loader.load("data/python-rag-frameworks.md")
    assert len(docs) == 1
    assert docs[0].doc_type == "markdown"
    assert len(docs[0].content) > 0
    headings = docs[0].metadata.get("headings", [])
    assert len(headings) > 0
    assert headings[0]["level"] == 1
    assert "概述" in headings[0]["text"] or "Python" in headings[0]["text"]


def test_load_txt():
    loader = DocumentLoader()
    docs = loader.load("data/chromadb-guide.txt")
    assert len(docs) == 1
    assert docs[0].doc_type == "txt"
    assert "ChromaDB" in docs[0].content


def test_load_directory():
    loader = DocumentLoader()
    docs = loader.load_directory("data")
    assert len(docs) >= 2
    types = {d.doc_type for d in docs}
    assert "markdown" in types
    assert "txt" in types


def test_supported_extensions():
    loader = DocumentLoader()
    assert ".pdf" in loader.SUPPORTED_EXTENSIONS
    assert ".md" in loader.SUPPORTED_EXTENSIONS
    assert ".txt" in loader.SUPPORTED_EXTENSIONS
    assert ".docx" not in loader.SUPPORTED_EXTENSIONS


if __name__ == "__main__":
    test_load_markdown()
    print("PASS: test_load_markdown")
    test_load_txt()
    print("PASS: test_load_txt")
    test_load_directory()
    print("PASS: test_load_directory")
    test_supported_extensions()
    print("PASS: test_supported_extensions")
    print("\nAll loader tests passed!")
