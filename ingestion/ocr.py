import os
from pathlib import Path
from typing import Iterable, List, Sequence
from dotenv import load_dotenv

from azure.ai.documentintelligence import DocumentIntelligenceClient
from azure.core.credentials import AzureKeyCredential
from langchain_core.documents import Document

load_dotenv(override=True)

DEFAULT_MODEL_ID = os.getenv(
    "AZURE_DOCUMENT_INTELLIGENCE_MODEL_ID",
    "prebuilt-layout"
)

DEFAULT_FEATURES = tuple(
    [feature.strip() for feature in os.getenv("AZURE_DOCUMENT_INTELLIGENCE_FEATURES", "ocrHighResolution").split(",") if feature.strip()]
)

class MissingEnvironmentVariable(RuntimeError):
    """Raised when an expected environment variable is missing."""

def _require_env(var_name: str) -> str:
    value = os.getenv(var_name)
    if not value:
        raise MissingEnvironmentVariable(
            f"{var_name} is required. Set it in your environment or in the .env file."
        )
    return value

def _client() -> DocumentIntelligenceClient:
    endpoint = _require_env("AZURE_DOCUMENT_INTELLIGENCE_ENDPOINT")
    key = _require_env("AZURE_DOCUMENT_INTELLIGENCE_KEY")
    return DocumentIntelligenceClient(endpoint, AzureKeyCredential(key))

def _slice_content(full_content: str, spans: Iterable) -> str:
    if not spans:
        return ""
    fragments: List[str] = []
    for span in spans:
        offset = getattr(span, "offset", 0)
        length = getattr(span, "length", 0)
        fragments.append(full_content[offset : offset + length])
    return "".join(fragments)

def _read_single_pdf(
    pdf_path: Path,
    *,
    client: DocumentIntelligenceClient,
    model_id: str = DEFAULT_MODEL_ID,
    features: Sequence[str] = DEFAULT_FEATURES,
) -> List[Document]:
    """Extract page-level Documents from a single PDF via Azure."""
    with pdf_path.open("rb") as pdf_bytes:
        pdf_bytes_data = pdf_bytes.read()

    poller = client.begin_analyze_document(
        model_id=model_id,
        body=pdf_bytes_data,
        content_type="application/pdf"
    )

    result = poller.result()
    full_content = getattr(result, "content", "")
    documents: List[Document] = []
    for page in getattr(result, "pages", []):
        page_text = _slice_content(full_content, page.spans).strip()
        metadata = {
            "page_number": page.page_number,
            "width": page.width,
            "height": page.height,
            "unit": page.unit,
            "file_name": pdf_path.name,
            "model_version": getattr(result, "model_version", "unknown"),
        }
        documents.append(Document(page_content=page_text, metadata=metadata))
    return documents

def read_pdf_with_content_understanding(
    pdf_paths: Path | str | List[Path | str],
    *,
    client: DocumentIntelligenceClient | None = None,
    model_id: str = DEFAULT_MODEL_ID,
    features: Sequence[str] = DEFAULT_FEATURES,
) -> List[Document]:
    """
    Read one or more PDFs via Azure Document Intelligence.
    """
    if isinstance(pdf_paths, (str, Path)):
        pdf_paths = [pdf_paths]

    paths = [Path(p) for p in pdf_paths]
    for p in paths:
        if not p.exists():
            raise FileNotFoundError(f"PDF not found: {p}")

    active_client = client or _client()
    all_documents: List[Document] = []

    for pdf_path in paths:
        print(f"  ➜ Processing: {pdf_path.name}")
        docs = _read_single_pdf(
            pdf_path,
            client=active_client,
            model_id=model_id,
            features=features,
        )
        print(f"    Extracted {len(docs)} pages from {pdf_path.name}")
        all_documents.extend(docs)

    return all_documents
