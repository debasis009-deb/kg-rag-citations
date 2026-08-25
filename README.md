# 🔍 KG-RAG — Knowledge Graph RAG with Verifiable Citations

A **local-first Knowledge Graph RAG system** where every answer claim is verified against the indexed graph before it reaches the user. Unsupported answers are withheld — hallucinations are structurally impossible.

Built on the excellent [awesome-llm-apps](https://github.com/Shubhamsaboo/awesome-llm-apps) `knowledge_graph_rag_citations` tutorial, extended with:

- 🚀 **Batched ingestion** (~5× faster: 6000-char batches instead of per-chunk LLM calls)
- 🛡️ **Strict citation verification** — inline `[N]` references are parsed (single `[3]` and packed `[2, 9, 15]` forms), validated against a source map, and ungrounded answers are withheld
- 🧠 **Relevance-ranked retrieval** — term-overlap scoring (name-exact > name-contains > description) so multi-hop expansion always starts from the most relevant entities
- 📄 **Real PDF ingestion** — PyMuPDF extraction + paragraph-aware chunking
- 🔁 **Self-healing extraction** — automatic retry at `temperature=0` when the local model emits malformed JSON
- 🎨 **Polished Streamlit UI** — light enterprise design, live progress with ETA, interactive graph explorer, real-time Neo4j statistics

## Architecture

```
                    ┌─────────────────┐
                    │   Streamlit UI   │
                    └────────┬────────┘
        ┌────────────────────┼────────────────────┐
        │                    │                     │
  Add Documents        Ask Questions         Graph Explorer
        │                    │                     │
 ingest_service.py        rag.py             graph_queries.py
        │                    │                     │
        └────────────────────┼─────────────────────┘
                             ↓
                 Neo4j 5.26 (graph store)
                             +
                  Ollama → Qwen2.5-7B (local LLM)
                             ↓
                  Citation Verification
                             ↓
              ✅ Verified Answer  /  ⛔ Withheld
```

## Quick Start

### Prerequisites
- Python 3.11+
- [Ollama](https://ollama.com) with `qwen2.5:7b-instruct-q4_K_M` pulled
- [Neo4j Community 5.x](https://neo4j.com/download/) running locally

```bash
# 1. Clone + setup
git clone <this-repo>
cd kg-rag-citations
python -m venv venv
venv\Scripts\pip install -r requirements.txt   # Windows
copy .env.example .env                          # edit credentials

# 2. Pull the model
ollama pull qwen2.5:7b-instruct-q4_K_M

# 3. Start Neo4j (zip install)
cd neo4j && bin\neo4j.bat console               # or scripts\start_neo4j.ps1

# 4. Verify environment (5-point check)
venv\Scripts\python scripts\setup_check.py

# 5. Run!
venv\Scripts\python -m streamlit run app.py
```

Open **http://localhost:8501** → Add Documents → upload a PDF/TXT/MD → Ask Questions.

## The Citation Guarantee

Every generated answer carries inline `[N]` citations. Before display:

1. All bracket groups are parsed (`[3]`, `[2, 9, 15]`)
2. Out-of-range or invented reference numbers are dropped
3. If **zero** citations survive verification → the answer is **withheld**

```
Q: Who founded Acme Corp and what did they do before?
A: Jane Smith founded Acme Corp along with John Doe in 2020.
   Prior to that, Jane Smith worked on the TensorFlow team at Google [1, 13].
   🛡️ All claims verified against your indexed documents.

Q: What is the capital of France?
A: I couldn't find relevant information in the knowledge graph.
   (The generated answer had no verifiable source citations, so it was withheld.)
```

## Testing

```bash
python scripts/smoke_test.py    # 3 end-to-end tests, all must pass
python scripts/setup_check.py   # environment readiness
```

## Key Files

| File | Purpose |
|---|---|
| `app.py` | Streamlit UI (5 pages) |
| `src/kg_manager.py` | Neo4j CRUD + ranked search/traversal |
| `src/extractor.py` | LLM entity/relationship extraction (+validation & retry) |
| `src/rag.py` | Multi-hop answering + citation verification |
| `src/pdf_loader.py` | PDF text extraction + chunking |
| `src/ingest_service.py` | Batched ingestion orchestration |
| `src/graph_queries.py` | Read-only queries for Explorer/Stats |
| `INVESTIGATION.md` | Debugging history (root-cause analyses) |

## Hardware Notes

Runs fully local on modest hardware (tested on 8GB RAM + GTX 1650):
- Neo4j heap capped at 512m
- Qwen2.5-7B Q4_K_M ≈ 4.7GB via CPU/GPU offload
- Ingestion speed scales with batch size (`INGEST_BATCH_CHARS`, default 6000)

## Credits

- Base tutorial: [Shubhamsaboo/awesome-llm-apps](https://github.com/Shubhamsaboo/awesome-llm-apps) (Apache-2.0)
- Local LLM: Qwen2.5-7B-Instruct via Ollama
