import json
import re
from pathlib import Path
from typing import Dict, List
from collections import OrderedDict
from langchain_core.documents import Document

CHAPTER_PATTERN = re.compile(r"CHAPTER\s+(\d+)", re.IGNORECASE)
SECTION_PATTERN = re.compile(r"(Innings|Net Practice|Googly)\s+([\d\.]+)", re.IGNORECASE)

def _is_heading_line(line: str) -> bool:
    """Check if a line is an all-caps heading (standalone, not too short)."""
    stripped = line.strip()
    if len(stripped) < 2:
        return False
    if not any(c.isalpha() for c in stripped):
        return False
    return all(not c.isalpha() or c.isupper() for c in stripped)

def _parse_page_number(text: str) -> int | None:
    """Extract start page from '5', '5-19', '20 - 24', '107 -115', etc."""
    m = re.match(r"^(\d+)\s*(?:-\s*\d+)?$", text.strip())
    return int(m.group(1)) if m else None

def extract_chapter_map_from_toc(documents: List[Document], toc_page_start: int, toc_page_end: int = None) -> Dict[int, str]:
    contents = documents[0].page_content
    lines = [l.strip() for l in contents.splitlines() if l.strip()]
    chapter_map = {}

    i = 0
    while i < len(lines):
        line = lines[i]

        # pattern: "1. Title"
        m = re.match(r"^\d+\.\s+(.*)$", line)
        if m and i + 1 < len(lines) and _parse_page_number(lines[i + 1]) is not None:
            title = m.group(1).strip()
            page = _parse_page_number(lines[i + 1])
            chapter_map[page] = title
            i += 2
            continue

        # pattern: "Title" on one line, page on next
        if _parse_page_number(line) is None and i + 1 < len(lines) and _parse_page_number(lines[i + 1]) is not None:
            title = line
            page = _parse_page_number(lines[i + 1])
            chapter_map[page] = title
            i += 2
            continue

        i += 1

    return chapter_map

def get_chapter_title(page_num: int, chapter_map: Dict[int, str]) -> str:
    current_chapter = "Unknown Chapter"
    start_pages = sorted(chapter_map.keys())
    for start_page in reversed(start_pages):
        if page_num >= start_page:
            current_chapter = chapter_map[start_page]
            break
    return current_chapter

def split_documents_by_section(documents: List[Document]) -> List[Document]:
    structured_docs: List[Document] = []
    chapter_map: Dict[int, str] = {}
    
    if documents and documents[0].metadata.get("page_number") == 1:
        chapter_map = extract_chapter_map_from_toc(documents, 1)
        print(f"Extracted chapter map: {chapter_map}")
    
    current_meta = {
        "chapter_number": None,
        "chapter_title": None,
        "section_type": "Preface",
        "section_id": "0",
        "start_page": None,
        "file_name": documents[0].metadata.get("file_name") if documents else None,
        "heading": None,
    }
    
    current_chunk_lines: List[str] = []
    current_heading: str | None = None
    current_page: int | None = None
    
    def flush_chunk() -> None:
        if not current_chunk_lines or current_page is None:
            return
        chunk_text = "".join(current_chunk_lines).strip()
        if not chunk_text:
            return
        
        metadata = current_meta.copy()
        metadata["heading"] = current_heading
        metadata["start_page"] = current_page
        metadata["chunk_length"] = len(chunk_text)
        
        if current_page > 1 and chapter_map:
            metadata["chapter_title"] = get_chapter_title(current_page, chapter_map)
        
        structured_docs.append(Document(page_content=chunk_text, metadata=metadata))
        current_chunk_lines.clear()
    
    for doc in documents:
        page_text = doc.page_content
        page_number = doc.metadata.get("page_number", 1)
        lines = page_text.splitlines(keepends=True)
        
        for line in lines:
            stripped_line = line.strip()
            
            # Chapter markers
            chapter_match = CHAPTER_PATTERN.search(stripped_line)
            if chapter_match:
                flush_chunk()
                current_meta["chapter_number"] = chapter_match.group(1)
                current_meta["chapter_title"] = stripped_line
                current_meta["section_type"] = "Chapter"
                current_meta["section_id"] = "0"
                current_heading = stripped_line
                current_page = page_number
                current_chunk_lines.append(line)
                continue
            
            # Section markers
            section_match = SECTION_PATTERN.search(stripped_line)
            if section_match:
                flush_chunk()
                current_meta["section_type"] = section_match.group(1).title()
                current_meta["section_id"] = section_match.group(2)
                current_heading = stripped_line
                current_page = page_number
                current_chunk_lines.append(line)
                continue
            
            # All-caps headings
            if _is_heading_line(stripped_line):
                flush_chunk()
                current_heading = stripped_line
                current_page = page_number
                current_chunk_lines.append(line)
                continue
            
            if current_page is None:
                current_page = page_number
            current_chunk_lines.append(line)
    
    flush_chunk()
    return structured_docs

def extract_chapters_with_topics(structured_documents: List[Document]) -> List[dict]:
    chapters: OrderedDict[str, list[str]] = OrderedDict()

    for doc in structured_documents:
        meta = doc.metadata or {}
        chapter_title = meta.get("chapter_title")
        heading = meta.get("heading")

        if not chapter_title or chapter_title == "Unknown Chapter":
            continue

        if chapter_title not in chapters:
            chapters[chapter_title] = []

        if (
            heading
            and heading != chapter_title
            and not CHAPTER_PATTERN.search(heading)
            and not SECTION_PATTERN.search(heading)
            and heading not in chapters[chapter_title]
        ):
            chapters[chapter_title].append(heading)

    result: List[dict] = []
    for c_idx, (ch_title, topics) in enumerate(chapters.items(), start=1):
        topic_list = [
            {"id": f"t{t_idx}", "title": t}
            for t_idx, t in enumerate(topics, start=1)
        ]
        result.append({
            "id": f"c{c_idx}",
            "title": ch_title,
            "topics": topic_list,
        })
    return result

def save_chapters_json(chapters: List[dict], out_path: Path | str) -> None:
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with out_path.open("w", encoding="utf-8") as fh:
        json.dump(chapters, fh, ensure_ascii=False, indent=2)
    print(f"Chapters JSON saved to {out_path}")
