"""
pdf_loader — PDF text extraction for real-document ingestion.

This module is the project's own extension beyond the upstream tutorial
(upstream only ships paste-able sample strings).

Interface:
    load_pdf(path) -> str                     # full text via PyMuPDF
    chunk_text(text, max_chars=1200) -> list  # overlap-free chunks

Chunking contract: each chunk becomes its own source_doc key
("{doc_name}#chunk{i}") so citations can point back to the exact chunk that
produced an entity. Chunks are split on paragraph boundaries where possible
so extracted entity descriptions stay coherent.
"""

from pathlib import Path


def load_pdf(path) -> str:
    """Extract full text from a PDF file using PyMuPDF."""
    import pymupdf  # local import keeps module import cheap for non-PDF pages

    path = Path(path)
    if not path.exists():
        raise FileNotFoundError(f"PDF not found: {path}")
    if path.suffix.lower() != ".pdf":
        raise ValueError(f"Not a PDF file: {path.name}")

    parts = []
    with pymupdf.open(path) as doc:
        for page in doc:
            text = page.get_text("text") or ""
            parts.append(text)
    return "\n".join(parts).strip()


def chunk_text(text: str, max_chars: int = 1200) -> list:
    """
    Split text into chunks of <= max_chars, preferring paragraph boundaries.

    Returns a list of non-empty chunk strings.
    """
    text = (text or "").strip()
    if not text:
        return []

    paragraphs = [p.strip() for p in text.split("\n\n") if p.strip()]

    # Merge paragraphs into <= max_chars buckets; hard-split any monster para.
    chunks, current = [], ""
    for para in paragraphs:
        while len(para) > max_chars:
            # Flush current first so order is preserved
            if current:
                chunks.append(current)
                current = ""
            chunks.append(para[:max_chars])
            para = para[max_chars:]
        para = para.strip()
        if not para:
            continue
        candidate = f"{current}\n\n{para}" if current else para
        if len(candidate) <= max_chars:
            current = candidate
        else:
            if current:
                chunks.append(current)
            current = para
    if current:
        chunks.append(current)

    return chunks
