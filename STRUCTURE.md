# KG-RAG with Verifiable Citations — Build Plan & Structure

**Location:** `D:\debasis\kg-rag-citations\`
**Based on:** Shubhamsaboo/awesome-llm-apps → `rag_tutorials/knowledge_graph_rag_citations` (repo-faithful: Streamlit + Ollama + Neo4j)
**Quality gates:** gstack-style review/QA checkpoint after every phase

---

## Environment Status (verified)

| Component | Status | Action Needed |
|---|---|---|
| Python 3.11.9 | ✅ Ready | venv only |
| Ollama v0.32.4 | ⚠️ Installed, no models, service idle | Pull `llama3.2:3b` (~2GB) in Phase 1 |
| Java 21 | ✅ Ready | None — Neo4j runs on this directly |
| Neo4j | ❌ Not installed | Download Community 5.x zip (~150MB) Phase 1 |
| Docker | ❌ Not installed | NOT needed (Neo4j zip instead) |
| RAM | 7.88 GB total | Neo4j heap = 512m (safe) |

---

## Final Directory Structure

```
kg-rag-citations/
├── README.md                  # Phase 6 — honest attribution + demo
├── requirements.txt           # DONE (streamlit, ollama, neo4j, dotenv, pymupdf)
├── .env.example               # NEO4J_URI / NEO4J_USER / NEO4J_PASSWORD / OLLAMA_MODEL
├── .env                       # real values (gitignored)
├── .gitignore                 # venv/, .env, neo4j/, __pycache__/
│
├── app.py                     # Phase 2 — Streamlit UI (repo-faithful 3 tabs:
│                              #   Add Documents / Ask Questions / View Graph)
│
├── src/
│   ├── __init__.py
│   ├── kg_manager.py          # KnowledgeGraphManager — Neo4j CRUD +
│   │                          #   semantic_search + find_related_entities(hops)
│   ├── extractor.py           # LLM entity/relationship extraction (JSON mode)
│   ├── rag.py                 # multi-hop answer generation + citation verify
│   └── pdf_loader.py          # Phase 4 extension — PyMuPDF text extraction
│
├── data/
│   └── sample_docs.py         # repo ke 2 sample docs + 1 apna healthcare doc
│
├── docs/                      # user-uploaded PDFs yahan
│
├── neo4j/                     # Phase 1 — unzipped Neo4j Community (gitignored)
│
├── scripts/
│   ├── start_neo4j.ps1        # one-click Neo4j console start
│   ├── setup_check.py         # verifies: ollama reachable? model pulled? neo4j up?
│   └── smoke_test.py          # end-to-end: add doc → ask → assert citations > 0
│
└── tests/
    └── test_pipeline.py       # Phase 5 QA gate
```

---

## Phases (each ends with a review checkpoint + update to you)

### Phase 0 — Setup & Skeleton (NEXT)
- venv + `pip install -r requirements.txt`
- All folders/files created as stubs with docstrings (NO logic yet)
- `.env.example`, `.gitignore`, `scripts/setup_check.py`
- **Checkpoint:** `setup_check.py` reports what's missing

### Phase 1 — Services (Ollama + Neo4j)
- Start Ollama service; pull `llama3.2:3b`
- Download Neo4j Community 5.x zip → `neo4j/`; set heap 512m in config; start
- **Acceptance:** `setup_check.py` all-green; `ollama run llama3.2 "Reply TEST_OK"` works; Neo4j Browser reachable at :7474

### Phase 2 — Core Port (repo logic → modular files)
- Port repo's single-file logic into `src/kg_manager.py`, `src/extractor.py`, `src/rag.py`, `app.py` UI
- Fix known repo bug already found: original `semantic_search` CONTAINS-matches the full question against entity names (can never match); port uses term-splitting (their fixed version)
- **gstack review:** code review pass before proceeding
- **Acceptance (smoke):** sample doc → entities+rels extracted → count printed

### Phase 3 — End-to-End Q&A
- Ask flow: search → 2-hop expansion → context w/ [N] refs → answer → citation verification
- **Acceptance:** GraphRAG sample doc pe "who developed it?" type multi-hop question → answer WITH ≥1 verified citation + reasoning trace visible

### Phase 4 — Extension (yahi tera actual contribution hai)
- Real PDF upload (PyMuPDF) → chunked ingestion into graph
- Apna healthcare/AI paper doc add karke demo banega
- **Acceptance:** PDF upload → graph stats update → question on PDF content answered with citations

### Phase 5 — Tests + No-Hallucination Gate
- `tests/test_pipeline.py`: extraction returns non-empty; citations attach; off-graph question → "couldn't find" response (NO invented answer)
- **gstack QA pass**

### Phase 6 — README + GitHub
- Honest attribution: "Built on awesome-llm-apps, extended with PDF ingestion pipeline"
- Demo GIF/screenshots, architecture diagram, resume bullet

---

## Hardware Reality Notes
- `llama3.2:3b` Q4 ≈ 2GB VRAM/RAM — 7.88GB RAM machine pe Neo4j(512m heap) + Ollama + Streamlit saath chalega
- Pehli inference cold-start slow hogi (~30–60s model load) — expected
- Agar RAM pressure dikhe: Neo4j heap 256m + sirf 1 Ollama instance keep-alive
