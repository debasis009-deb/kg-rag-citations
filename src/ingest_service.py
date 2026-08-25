"""
ingest_service — document ingestion orchestration for the UI.

Phase 2: connects the Add Documents page to the EXISTING pipeline
(extractor + kg_manager). No backend logic is modified — this module only
sequences it and returns per-stage results so the UI can show REAL progress.

Flow:
    read file -> (pdf? extract text) -> chunk (PDFs) ->
    per-chunk LLM extraction -> validation -> Neo4j writes

Every stage reports actual counts. Failures raise IngestError with the real
message — the UI shows it in an error card, never silently.
"""

import hashlib
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, List, Optional

from src.extractor import Entity, Relationship, extract_entities_with_llm
from src.kg_manager import KnowledgeGraphManager
from src.pdf_loader import chunk_text, load_pdf


class IngestError(Exception):
    """Raised with a user-presentable message when ingestion truly fails."""


@dataclass
class IngestResult:
    document_name: str
    size_bytes: int
    pages: int = 0
    chunks: int = 0
    batches: int = 0
    entities: int = 0
    relationships: int = 0
    source_docs: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)


ProgressFn = Optional[Callable[[str], None]]


def ingest_document(
    file_bytes: bytes,
    filename: str,
    progress: ProgressFn = None,
) -> IngestResult:
    """
    Ingest one uploaded document into the knowledge graph.

    progress: optional callback receiving human-readable stage strings,
              used by the Streamlit UI for real status updates.
    """
    say = progress or (lambda msg: None)

    name = Path(filename).name
    lower = name.lower()
    if not lower.endswith((".pdf", ".txt", ".md")):
        raise IngestError("Only PDF, TXT or MD files are supported.")

    # Stage 1-2: read + extract text
    say(f"Reading {name}…")
    if lower.endswith(".pdf"):
        tmp_dir = Path(os.getenv("UPLOAD_DIR", "docs"))
        tmp_dir.mkdir(parents=True, exist_ok=True)
        tmp_path = tmp_dir / name
        tmp_path.write_bytes(file_bytes)
        try:
            say("Extracting PDF text…")
            text = load_pdf(tmp_path)
            import pymupdf  # page count only; load_pdf already opened it once
            with pymupdf.open(tmp_path) as doc:
                pages = doc.page_count
        except Exception as e:
            raise IngestError(f"Could not read PDF: {e}") from e
    else:
        pages = 1
        try:
            text = file_bytes.decode("utf-8", errors="replace")
        except Exception as e:
            raise IngestError(f"Could not decode text file: {e}") from e

    text = (text or "").strip()
    if len(text) < 80:
        raise IngestError(
            "Document has almost no extractable text (scanned/image PDF?). "
            "Text-based documents only."
        )

    # Stage 3: chunk
    say("Chunking document…")
    chunks = chunk_text(text, max_chars=1200)
    if not chunks:
        raise IngestError("Document produced no readable chunks.")

    # SPEED: batch chunks together so N LLM calls become ~N/5.
    # 6000 chars fits qwen2.5's 8k context with room for the JSON output.
    BATCH_CHARS = int(os.getenv("INGEST_BATCH_CHARS", "6000"))
    batches: List[str] = []
    current_batch = ""
    for ch in chunks:
        candidate = f"{current_batch}\n\n{ch}" if current_batch else ch
        if len(candidate) <= BATCH_CHARS:
            current_batch = candidate
        else:
            if current_batch:
                batches.append(current_batch)
            current_batch = ch
    if current_batch:
        batches.append(current_batch)

    if len(batches) == 1:
        batch_keys = [Path(name).stem]
    else:
        batch_keys = [f"{Path(name).stem}#part{i}" for i in range(len(batches))]

    # Connect graph once; keep open through ingestion
    graph = KnowledgeGraphManager(
        os.getenv("NEO4J_URI", "bolt://localhost:7687"),
        os.getenv("NEO4J_USER", "neo4j"),
        os.getenv("NEO4J_PASSWORD", "password"),
    )

    total_e, total_r = 0, 0
    warnings: List[str] = []
    result = IngestResult(
        document_name=name,
        size_bytes=len(file_bytes),
        pages=pages,
        chunks=len(chunks),
        batches=len(batches),
        source_docs=batch_keys,
    )

    import warnings as _w

    try:
        for i, (batch, key) in enumerate(zip(batches, batch_keys), start=1):
            say(f"Extracting entities — batch {i}/{len(batches)}…")

            with _w.catch_warnings(record=True) as caught:
                _w.simplefilter("always")
                entities: List[Entity] = []
                relationships: List[Relationship] = []
                try:
                    entities, relationships = extract_entities_with_llm(batch, key)
                except Exception as e:  # extractor already guards; belt+braces
                    warnings.append(f"Batch {i}: extraction error ({e})")
                    continue
            for wmsg in caught:
                txt = str(wmsg.message)
                if "skipped invalid" in txt or "No valid relationships" in txt:
                    warnings.append(f"Batch {i}: {txt.split('—')[0].strip()}")

            # Stage 4-5: validation happened inside extractor (trust boundary);
            # Stage 6: Neo4j storage
            say(f"Storing batch {i}/{len(batches)} in Neo4j…")
            for ent in entities:
                graph.add_entity(ent)
            for rel in relationships:
                graph.add_relationship(rel)

            total_e += len(entities)
            total_r += len(relationships)

            if not entities:
                warnings.append(f"Batch {i}: no entities extracted")

        if total_e == 0:
            raise IngestError(
                "Entity extraction returned nothing for every chunk. "
                "The LLM may be overloaded — try again."
            )
    finally:
        graph.close()

    result.entities = total_e
    result.relationships = total_r
    result.warnings = warnings

    say("Index ready ✓")
    return result
