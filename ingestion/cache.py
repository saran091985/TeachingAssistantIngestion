import json
from pathlib import Path
from typing import List
from langchain_core.documents import Document

def _serialize_documents(documents: List[Document]) -> List[dict]:
    return [
        {"page_content": doc.page_content, "metadata": doc.metadata or {}}
        for doc in documents
    ]

def _deserialize_documents(payload: List[dict]) -> List[Document]:
    docs: List[Document] = []
    for item in payload:
        docs.append(
            Document(page_content=item.get("page_content", ""), metadata=item.get("metadata") or {})
        )
    return docs

def save_page_documents(documents: List[Document], cache_path: Path | str) -> None:
    """Save page documents to JSON. Appends to the file if it already exists."""
    cache_path = Path(cache_path)
    cache_path.parent.mkdir(parents=True, exist_ok=True)

    existing: List[dict] = []
    if cache_path.exists() and cache_path.stat().st_size > 0:
        with cache_path.open("r", encoding="utf-8") as fh:
            existing = json.load(fh)
        print(f"  Existing cache has {len(existing)} entries — appending.")

    merged = existing + _serialize_documents(documents)
    with cache_path.open("w", encoding="utf-8") as fh:
        json.dump(merged, fh, ensure_ascii=False, indent=2)

def load_page_documents(cache_path: Path | str) -> List[Document]:
    cache_path = Path(cache_path)
    if not cache_path.exists():
        raise FileNotFoundError(f"Cache not found at {cache_path}")
    with cache_path.open("r", encoding="utf-8") as fh:
        payload = json.load(fh)
    return _deserialize_documents(payload)
