import shutil
from pathlib import Path
from typing import List, Callable

from .ocr import read_pdf_with_content_understanding
from .splitter import split_documents_by_section, extract_chapters_with_topics, save_chapters_json
from .vectorstore import build_persistent_chroma_store, build_qdrant_store
from .cache import save_page_documents, load_page_documents

def run_ingestion_pipeline(
    pdf_paths: Path | str | List[Path | str],
    *,
    persist_directory: Path | str | None = None,
    collection_name: str = "maths-textbook",
    force_rebuild: bool = False,
    cache_path: Path | str | None = None,
    use_cache: bool = False,
    vector_db: str = "qdrant",
    chapters_json: Path | str | None = None,
    progress_callback: Callable[[str], None] | None = None
) -> str:
    """Run the complete ingestion pipeline and return a summary log."""
    
    def log(msg: str):
        if progress_callback:
            progress_callback(msg)
        print(msg)
        
    logs: List[str] = []
    def _log(msg: str):
        logs.append(msg)
        log(msg)

    if vector_db == "chroma":
        if not persist_directory:
            raise ValueError("persist_directory must be provided for Chroma.")
        persist_path = Path(persist_directory)
        if persist_path.exists() and any(persist_path.iterdir()):
            if not force_rebuild:
                raise FileExistsError(
                    f"{persist_path} already contains vectors. "
                    "Enable Force Rebuild to overwrite."
                )
            shutil.rmtree(persist_path)

    if use_cache and cache_path:
        _log(f"Loading page documents from cache: {cache_path}")
        page_documents = load_page_documents(cache_path)
    else:
        _log("Reading PDF(s) with Azure Content Understanding…")
        page_documents = read_pdf_with_content_understanding(pdf_paths)
        _log(f"Extracted {len(page_documents)} page documents total.")
        if cache_path:
            _log(f"Caching page documents to {cache_path}")
            save_page_documents(page_documents, cache_path)

    _log("Structuring documents by sections…")
    structured_documents = split_documents_by_section(page_documents)
    _log(f"Generated {len(structured_documents)} structured chunks.")

    if chapters_json:
        chapters = extract_chapters_with_topics(structured_documents)
        save_chapters_json(chapters, chapters_json)
        _log(f"Extracted {len(chapters)} chapters with topics.")

    if vector_db == "chroma":
        _log("Persisting embeddings in Chroma…")
        build_persistent_chroma_store(
            structured_documents,
            persist_directory=persist_directory,
            collection_name=collection_name,
        )
        _log(f"Vector store persisted to {persist_directory}.")
    elif vector_db == "qdrant":
        _log("Persisting embeddings in Qdrant…")
        build_qdrant_store(
            structured_documents,
            collection_name=collection_name,
        )
        _log(f"Vector store persisted to Qdrant collection '{collection_name}'.")
    else:
        raise ValueError(f"Unknown vector_db type: {vector_db!r}")
        
    _log("Pipeline completed successfully!")
    return "\n".join(logs)
