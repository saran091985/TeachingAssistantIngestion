import os
from pathlib import Path
from typing import List

from langchain_core.documents import Document
from langchain_openai import OpenAIEmbeddings
from langchain_community.vectorstores import Chroma

try:
    from langchain_qdrant import QdrantVectorStore
    from qdrant_client import QdrantClient
    from qdrant_client.models import Distance, VectorParams
    _HAS_QDRANT = True
except ImportError:
    QdrantVectorStore = None  # type: ignore
    QdrantClient = None  # type: ignore
    Distance = None  # type: ignore
    VectorParams = None  # type: ignore
    _HAS_QDRANT = False


def build_persistent_chroma_store(
    structured_documents: List[Document],
    *,
    persist_directory: Path | str,
    collection_name: str = "maths-textbook",
    embeddings: OpenAIEmbeddings | None = None,
):
    if not structured_documents:
        raise ValueError("No structured documents supplied to build the vector store.")

    embeddings = embeddings or OpenAIEmbeddings()
    persist_directory = Path(persist_directory)
    persist_directory.mkdir(parents=True, exist_ok=True)

    vector_store = Chroma.from_documents(
        structured_documents,
        embeddings,
        persist_directory=str(persist_directory),
        collection_name=collection_name,
    )
    vector_store.persist()
    return vector_store


def load_saved_vector_store(
    *,
    persist_directory: Path | str,
    collection_name: str = "maths-textbook",
    embeddings: OpenAIEmbeddings | None = None,
):
    persist_directory = Path(persist_directory)
    if not persist_directory.exists():
        raise FileNotFoundError(
            f"No vector store found at {persist_directory}. Run the ingestion first."
        )
    embeddings = embeddings or OpenAIEmbeddings()
    return Chroma(
        persist_directory=str(persist_directory),
        collection_name=collection_name,
        embedding_function=embeddings,
    )


def build_qdrant_store(
    structured_documents: List[Document],
    *,
    collection_name: str = "maths-textbook",
    embeddings: OpenAIEmbeddings | None = None,
):
    """
    Build (or upsert into) a Qdrant Cloud vector store.
    """
    if not _HAS_QDRANT:
        raise ImportError(
            "Qdrant support requires langchain-qdrant and qdrant-client. "
        )
    if not structured_documents:
        raise ValueError("No structured documents supplied to build the vector store.")

    embeddings = embeddings or OpenAIEmbeddings()

    quadrant_url = os.environ["QDRANT_URL"]
    quadrant_apikey = os.environ["QDRANT_API_KEY"]

    client = QdrantClient(url=quadrant_url, api_key=quadrant_apikey)

    existing = [c.name for c in client.get_collections().collections]

    vector_store = QdrantVectorStore(
        client=client,
        collection_name=collection_name,
        embedding=embeddings,
    )

    if collection_name not in existing:
        client.create_collection(
            collection_name=collection_name,
            vectors_config=VectorParams(size=1536, distance=Distance.COSINE),
        )
        vector_store.add_documents(structured_documents)

    return vector_store


def load_qdrant_store(
    *,
    collection_name: str = "maths-textbook",
    embeddings: OpenAIEmbeddings | None = None,
):
    """
    Connect to an existing Qdrant Cloud collection.
    """
    if not _HAS_QDRANT:
        raise ImportError(
            "Qdrant support requires langchain-qdrant and qdrant-client. "
        )
    embeddings = embeddings or OpenAIEmbeddings()

    client = QdrantClient(
        url=os.environ["QDRANT_URL"],
        api_key=os.environ["QDRANT_API_KEY"],
    )

    return QdrantVectorStore(
        client=client,
        collection_name=collection_name,
        embedding=embeddings,
    )
