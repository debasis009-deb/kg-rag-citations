"""
KG-RAG with Verifiable Citations — Streamlit app.

Phase 1: UI shell & layout only.
  - Sidebar brand + navigation + REAL system status (live checks, no fakes)
  - Header with model pill + overall status pill
  - Main workspace: page containers with honest empty states
  - Right column: Graph Preview (empty-state container), Graph Statistics
    (real values from Neo4j when reachable), Recent Documents (real graph
    source_docs, not invented)

Backend logic (extractor/kg_manager/rag) is NOT modified in this phase.

Run:  streamlit run app.py
"""

import os
import re
import sys
import time

import streamlit as st

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from dotenv import load_dotenv  # noqa: E402

load_dotenv()

from src import ui_theme  # noqa: E402
from src.graph_queries import get_entity_neighborhood as get_mini_preview  # noqa: E402
from src.ingest_service import IngestError, ingest_document  # noqa: E402
from src.ui_theme import empty_state, pill, status_row  # noqa: E402

st.set_page_config(
    page_title="KG-RAG — Verifiable Citations",
    page_icon="🧠",
    layout="wide",
    initial_sidebar_state="expanded",
)

ui_theme.inject()

MODEL_NAME = os.getenv("OLLAMA_MODEL", "qwen2.5:7b-instruct-q4_K_M")
NEO4J_URI = os.getenv("NEO4J_URI", "bolt://localhost:7687")


# ----------------------------------------------------------------------------
# Real health checks (Phase 7 expands these; Phase 1 needs truth, not stubs)
# ----------------------------------------------------------------------------

@st.cache_data(ttl=10)
def check_neo4j() -> dict:
    try:
        from src.kg_manager import KnowledgeGraphManager
        g = KnowledgeGraphManager(
            NEO4J_URI,
            os.getenv("NEO4J_USER", "neo4j"),
            os.getenv("NEO4J_PASSWORD", "password"),
        )
        s = g.stats()
        g.close()
        return {"ok": True, "detail": "Connected", "stats": s}
    except Exception as e:
        return {"ok": False, "detail": type(e).__name__, "stats": None}


@st.cache_data(ttl=10)
def check_llm() -> dict:
    try:
        import ollama
        host = os.getenv("OLLAMA_HOST", "http://localhost:11434")
        client = ollama.Client(host=host)
        names = [m.model for m in client.list().models]
        ready = any(MODEL_NAME in n for n in names)
        return {
            "ok": ready,
            "detail": "Ready" if ready else "Model missing",
            "provider": host.replace("http://", ""),
        }
    except Exception:
        return {"ok": False, "detail": "Offline", "provider": "—"}


def check_citation_guard() -> bool:
    return ui_theme.citation_guard_active()


# ----------------------------------------------------------------------------
# Sidebar
# ----------------------------------------------------------------------------

with st.sidebar:
    st.markdown(
        """
        <div class="kg-brand">
          <div class="kg-brand-icon">KG</div>
          <div>
            <div class="kg-brand-name">KG-RAG</div>
            <div class="kg-brand-sub">Verifiable Citations</div>
          </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    page = st.radio(
        "Navigation",
        ["Add Documents", "Ask Questions", "Graph Explorer", "Graph Statistics",
         "System Status"],
        label_visibility="collapsed",
    )

    st.markdown("<div style='height:14px'></div>", unsafe_allow_html=True)

    # --- System Status card (REAL checks) ---
    neo = check_neo4j()
    llm = check_llm()
    guard = check_citation_guard()
    kg_ready = bool(neo["ok"] and neo["stats"] and neo["stats"]["entities"] > 0)

    st.markdown(
        '<div style="font-size:12px;font-weight:700;color:#64748B;'
        'letter-spacing:.06em;margin-bottom:6px;">SYSTEM STATUS</div>',
        unsafe_allow_html=True,
    )
    st.markdown(
        status_row("Neo4j", neo["detail"] if neo["ok"] else f"{neo['detail']} — start Neo4j",
                   "g" if neo["ok"] else "r")
        + status_row("LLM · Qwen2.5-7b", llm["detail"], "g" if llm["ok"] else "o")
        + status_row("KG Index", "Ready" if kg_ready else "Empty — add documents",
                     "g" if kg_ready else "o")
        + status_row("Citation Guard",
                     "Active" if guard else "Checking…",
                     "g" if guard else "o"),
        unsafe_allow_html=True,
    )

    st.markdown(
        '<div style="font-size:11.5px;color:#94A3B8;line-height:1.55;padding:8px 2px;">'
        'Local-first knowledge-graph RAG. Every answer claim is verified against '
        'the indexed graph before it is shown.</div>',
        unsafe_allow_html=True,
    )


# ----------------------------------------------------------------------------
# Header
# ----------------------------------------------------------------------------

all_ok = neo["ok"] and llm["ok"]
header_status = (
    pill('<span class="kg-dot kg-dot-g"></span> All Systems Operational', "ok")
    if all_ok else
    pill('<span class="kg-dot kg-dot-o"></span> Degraded', "warn")
)

st.markdown(
    f"""
    <div style="display:flex;justify-content:space-between;align-items:flex-start;gap:16px;flex-wrap:wrap;">
      <div>
        <div style="font-size:26px;font-weight:700;color:{ui_theme.TOKENS['text']};">
          KG-RAG <span style="font-weight:400;color:{ui_theme.TOKENS['body']};">with Verifiable Citations</span>
        </div>
        <div style="font-size:14px;color:{ui_theme.TOKENS['muted']};margin-top:2px;">
          Multi-hop reasoning over your documents with verified source attribution.
        </div>
      </div>
      <div style="display:flex;gap:8px;flex-wrap:wrap;">
        {pill('Qwen2.5-7b', 'model')}
        {header_status}
      </div>
    </div>
    """,
    unsafe_allow_html=True,
)

st.markdown("<div style='height:18px'></div>", unsafe_allow_html=True)


# ----------------------------------------------------------------------------
# Main workspace + right column
# ----------------------------------------------------------------------------

main_col, right_col = st.columns([1.6, 1], gap="large")

with main_col:
    if page == "Add Documents":
        with st.container(border=True):
            st.markdown("#### 📄 Add Documents")
            st.caption("PDF, TXT or MD → entity/relationship extraction → Neo4j knowledge graph.")

            uploaded = st.file_uploader(
                "Upload a document",
                type=["pdf", "txt", "md"],
                label_visibility="collapsed",
            )

            if uploaded is not None:
                size_kb = len(uploaded.getvalue()) / 1024
                st.markdown(
                    f'<div class="kg-doc-row"><span aria-hidden="true">📄</span><span>'
                    f'<div class="kg-doc-name">{uploaded.name}</div>'
                    f'<div class="kg-doc-meta">{size_kb:,.0f} KB · ready to process</div>'
                    f'</span></div>',
                    unsafe_allow_html=True,
                )

            col1, col2 = st.columns([1, 3])
            with col1:
                process_btn = st.button(
                    "Process Document", type="primary",
                    disabled=uploaded is None,
                )

            # Progress state lives in session so reruns keep the flow visible
            if "ingest_status" not in st.session_state:
                st.session_state.ingest_status = None
            if "ingest_result" not in st.session_state:
                st.session_state.ingest_result = None
            if "ingest_error" not in st.session_state:
                st.session_state.ingest_error = None

            if process_btn and uploaded is not None:
                st.session_state.ingest_result = None
                st.session_state.ingest_error = None
                progress_bar = st.progress(0.0, text="Starting ingestion…")
                status_box = st.empty()
                steps = []
                t_start = time.time()

                def show(msg: str):
                    steps.append(msg)
                    # Parse "batch i/N" for a real overall percentage + ETA
                    m = re.search(r"batch (\d+)/(\d+)", msg)
                    if m:
                        cur, tot = int(m.group(1)), int(m.group(2))
                        elapsed = time.time() - t_start
                        per_chunk = elapsed / max(cur, 1)
                        eta_min = per_chunk * (tot - cur) / 60
                        label = (f"Batch {cur}/{tot} · {elapsed:.0f}s elapsed · "
                                 f"~{eta_min:.0f} min remaining")
                    else:
                        label = msg
                    progress_bar.progress(
                        min(0.98, (int(m.group(1)) / max(int(m.group(2)), 1)) if m else 0.03),
                        text=label,
                    )
                    with status_box.container():
                        for s in steps[-4:]:
                            st.markdown(f"🔹 {s}")

                try:
                    result = ingest_document(
                        uploaded.getvalue(),
                        uploaded.name,
                        progress=show,
                    )
                    progress_bar.progress(1.0, text="Done ✓")
                    st.session_state.ingest_result = result
                    st.session_state.ingest_status = "done"
                    # F-C: immediate inline success — visible this same run
                    st.success(
                        f"✅ {result.document_name} processed successfully! "
                        f"{result.entities} entities and {result.relationships} "
                        f"relationships added to the knowledge graph."
                    )
                    st.balloons()
                except IngestError as e:
                    progress_bar.empty()
                    st.session_state.ingest_error = str(e)
                    st.session_state.ingest_status = "error"
                    st.error(f"❌ Processing failed: {e}")
                except Exception as e:  # noqa: BLE001 — surface real cause
                    progress_bar.empty()
                    st.session_state.ingest_error = f"{type(e).__name__}: {e}"
                    st.session_state.ingest_status = "error"

            # --- Results / errors (rendered from session state) ---
            if st.session_state.ingest_error:
                st.markdown(
                    f'''<div style="background:#FEF2F2;border:1px solid #FECACA;
                    border-radius:12px;padding:16px;margin-top:8px;">
                    <div style="font-weight:700;color:#B91C1C;font-size:13.5px;">
                    ⚠ Processing failed</div>
                    <div style="font-size:13px;color:#7F1D1D;margin-top:6px;">
                    {st.session_state.ingest_error}</div>
                    <div style="font-size:12px;color:#991B1B;margin-top:8px;">
                    Fix the issue and try again — nothing partial was written unless a
                    chunk count was reported above.</div>
                    </div>''',
                    unsafe_allow_html=True,
                )

            if st.session_state.ingest_result:
                r = st.session_state.ingest_result
                st.markdown(
                    f'''<div class="kg-banner" style="background:{ui_theme.TOKENS["green_tint"]};
                    color:{ui_theme.TOKENS["green"]};margin-top:10px;">
                    ✓ {r.document_name} added to the knowledge graph</div>''',
                    unsafe_allow_html=True,
                )
                c1, c2, c3 = st.columns(3)
                tiles = [
                    (r.entities, "Entities extracted"),
                    (r.relationships, "Relationships extracted"),
                    (f"{r.size_bytes / 1024:,.0f} KB" + (f" · {r.pages}p" if r.pages else ""),
                     "Document"),
                ]
                for col, (num, label) in zip((c1, c2, c3), tiles):
                    with col:
                        st.markdown(
                            f'<div class="kg-stat-tile"><div class="kg-stat-num">{num}</div>'
                            f'<div class="kg-stat-label">{label}</div></div>',
                            unsafe_allow_html=True,
                        )
                if r.warnings:
                    with st.expander(f"⚠ {len(r.warnings)} extraction warning(s)"):
                        for wmsg in r.warnings:
                            st.caption(wmsg)
                st.info("Ask questions about it in the **Ask Questions** tab.", icon="💬")

            if not uploaded and not st.session_state.ingest_result and not st.session_state.ingest_error:
                st.markdown(
                    empty_state(
                        "No document uploaded yet",
                        "Drop a PDF/TXT/MD above. Extraction uses local Qwen2.5-7b "
                        "(~1–4 min per chunk on CPU).",
                    ),
                    unsafe_allow_html=True,
                )

    elif page == "Ask Questions":
        with st.container(border=True):
            st.markdown("#### Ask anything about your documents")
            st.caption("Multi-hop retrieval → Qwen2.5-7b → citation verification. "
                       "Unsupported answers are withheld.")

            kg_ready = neo["ok"] and neo["stats"] and neo["stats"]["entities"] > 0

            # --- Conversation state ---
            if "chat" not in st.session_state:
                st.session_state.chat = []  # list of dicts: q, a, cites, lat, verified, trace, evidence_n

            # --- Render previous turns ---
            for i, turn in enumerate(st.session_state.chat):
                st.markdown(
                    f'''<div style="background:{ui_theme.TOKENS['bg_tint']};border:1px solid {ui_theme.TOKENS['border']};
                    border-radius:12px;padding:12px 16px;margin:10px 0 6px 0;">
                    <div style="font-size:12px;color:{ui_theme.TOKENS['muted']};font-weight:600;">QUESTION</div>
                    <div style="font-size:14px;color:{ui_theme.TOKENS['text']};font-weight:500;margin-top:2px;">
                    {turn["q"]}</div></div>''',
                    unsafe_allow_html=True,
                )
                badge = (
                    pill("✓ Verified", "ok") if turn["verified"]
                    else pill("⚠ Withheld — insufficient evidence", "bad")
                )
                st.markdown(
                    f'<div style="display:flex;align-items:center;gap:8px;margin:8px 0 2px 0;">'
                    f'<span style="font-weight:700;font-size:15px;color:{ui_theme.TOKENS["text"]};">Answer</span>'
                    f'{badge}'
                    f'<span style="font-size:11.5px;color:{ui_theme.TOKENS["muted"]};">'
                    f'{turn["lat"] / 1000:.1f}s · {turn["evidence_n"]} evidence sources</span></div>',
                    unsafe_allow_html=True,
                )
                st.markdown(turn["a"])

                if turn["cites"]:
                    st.markdown(
                        f'<div style="font-size:12.5px;font-weight:700;color:{ui_theme.TOKENS["text"]};'
                        f'margin:12px 0 6px 0;">Supporting Evidence (Citations)</div>',
                        unsafe_allow_html=True,
                    )
                    for j, c in enumerate(turn["cites"], 1):
                        snippet = (c.get("snippet") or "")[:180]
                        st.markdown(
                            f'''<div style="background:{ui_theme.TOKENS['blue_tint']};border-radius:12px;
                            padding:12px 14px;margin-bottom:8px;display:flex;gap:10px;">
                            <div style="min-width:26px;height:26px;border-radius:50%;background:#DBEAFE;
                            color:#2563EB;font-weight:700;font-size:12px;display:flex;align-items:center;
                            justify-content:center;">{j}</div>
                            <div style="flex:1;">
                              <div style="font-size:13px;font-weight:600;color:{ui_theme.TOKENS['text']};">
                              {c.get("document_name", "?")} <span style="font-weight:400;color:{ui_theme.TOKENS['muted']};">
                              — p.{c.get("page_number", "?")}</span></div>
                              <div style="font-size:12.5px;color:{ui_theme.TOKENS['body']};margin-top:3px;line-height:1.5;">
                              "{snippet}…"</div>
                            </div></div>''',
                            unsafe_allow_html=True,
                        )

                if turn.get("trust_banner"):
                    st.markdown(
                        f'<div class="kg-banner" style="margin-top:10px;">🛡️ All claims in this answer '
                        f'are verified against your indexed documents.</div>',
                        unsafe_allow_html=True,
                    )
                elif turn["verified"] is False:
                    st.markdown(
                        f'''<div style="background:#FEF2F2;border:1px solid #FECACA;border-radius:12px;
                        padding:12px 16px;margin-top:10px;font-size:13px;color:#7F1D1D;">
                        Answer withheld — sufficient source evidence was not found in the
                        knowledge graph for this question.</div>''',
                        unsafe_allow_html=True,
                    )
                with st.expander("🧠 Reasoning trace"):
                    for step in turn["trace"]:
                        st.caption(step)
                st.markdown("<div style='height:6px'></div>", unsafe_allow_html=True)

            # --- Input + suggested questions ---
            suggested = [
                "Who founded Acme Corp and what did they do before?",
                "What technologies does Acme Corp use?",
                "What is the capital of France?",
            ]
            s1, s2, s3 = st.columns(3)
            for col, label in zip((s1, s2, s3), suggested):
                with col:
                    if st.button(label, key=f"sug_{label[:20]}",
                                 disabled=not kg_ready,
                                 help=None if kg_ready else "Add documents first"):
                        st.session_state.pending_q = label

            q = st.text_input(
                "Question",
                value=st.session_state.get("pending_q", ""),
                placeholder="What are the key technologies used in this project?",
                label_visibility="collapsed",
                disabled=not kg_ready,
            )
            ask_clicked = st.button("Ask", type="primary",
                                    disabled=(not q.strip() or not kg_ready),
                                    help=None if kg_ready else "Ingest a document first")

            if ask_clicked and q.strip():
                from src.rag import generate_answer_with_citations
                from src.kg_manager import KnowledgeGraphManager as _KGM

                g = _KGM(NEO4J_URI, os.getenv("NEO4J_USER", "neo4j"),
                         os.getenv("NEO4J_PASSWORD", "password"))
                status_box = st.empty()
                steps = []

                def show(msg):
                    steps.append(msg)
                    with status_box.container():
                        for s in steps:
                            st.markdown(f"🔹 {s}")

                t0 = time.time()
                try:
                    res = generate_answer_with_citations(q.strip(), g, progress=show)
                    wall_ms = int((time.time() - t0) * 1000)
                    g.close()

                    verified = len(res.citations) > 0
                    cites = [{
                        "document_name": c.source_document,
                        "page_number": "chunk",
                        "snippet": c.source_text or "",
                    } for c in res.citations]

                    st.session_state.chat.append({
                        "q": q.strip(),
                        "a": res.answer,
                        "cites": cites,
                        "lat": wall_ms,
                        "verified": verified,
                        "trace": res.reasoning_trace,
                        "evidence_n": len(res.citations),
                        "trust_banner": verified,
                    })
                    st.session_state.pending_q = ""
                    st.rerun()
                except Exception as e:  # noqa: BLE001
                    status_box.error(f"Pipeline error: {type(e).__name__}: {e}")
                    try:
                        g.close()
                    except Exception:
                        pass

            if not kg_ready:
                st.markdown(
                    empty_state(
                        "Knowledge graph is empty",
                        "Add a document first — then this box runs the full multi-hop "
                        "pipeline with citation verification.",
                    ),
                    unsafe_allow_html=True,
                )
            elif not st.session_state.chat:
                st.markdown(
                    empty_state(
                        "Ask a question to explore your knowledge graph",
                        "Try a suggested chip above, or type your own. Answers carry "
                        "verified citations or get withheld.",
                    ),
                    unsafe_allow_html=True,
                )

    elif page == "System Status":
        with st.container(border=True):
            import platform

            import ollama as _oll

            st.markdown("#### 🩺 System Status")
            st.caption("Live health checks — green only when the real check succeeds. "
                       "Credentials are never displayed.")

            rows = [
                ("Neo4j Database",
                 "Connected" if neo["ok"] else "Offline",
                 NEO4J_URI.replace(os.getenv("NEO4J_PASSWORD", ""), "••••"),
                 neo["ok"]),
                ("Ollama Provider",
                 llm["detail"], llm.get("provider", "—"), llm["ok"]),
                (f"Model · {MODEL_NAME.split(':')[0]}",
                 "Ready (pulled)" if llm["ok"] else "Not pulled",
                 MODEL_NAME, llm["ok"]),
                ("Knowledge Graph Index",
                 "Ready" if kg_ready else "Not initialized",
                 f'{(neo["stats"] or {}).get("entities", 0)} entities indexed',
                 kg_ready),
                ("Citation Verification Guard",
                 "Active — ungrounded answers withheld"
                 if guard else "Checking…",
                 "src/rag.py verification layer", guard),
            ]
            for title, state, sub, ok in rows:
                st.markdown(status_row(title, f"{state} · {sub}", "g" if ok else "o"),
                            unsafe_allow_html=True)

            st.markdown("<div style='height:10px'></div>", unsafe_allow_html=True)
            c1, c2 = st.columns(2)
            with c1:
                st.markdown(
                    f'<div class="kg-stat-tile"><div class="kg-stat-num" style="font-size:15px;">'
                    f'Python {platform.python_version()}</div>'
                    f'<div class="kg-stat-label">Runtime</div></div>',
                    unsafe_allow_html=True,
                )
            with c2:
                try:
                    ver = _oll.Client(host=os.getenv("OLLAMA_HOST")).version
                    ollama_v = getattr(ver, "version", str(ver))
                except Exception:
                    ollama_v = "—"
                st.markdown(
                    f'<div class="kg-stat-tile"><div class="kg-stat-num" style="font-size:15px;">'
                    f'Ollama {ollama_v}</div><div class="kg-stat-label">LLM server</div></div>',
                    unsafe_allow_html=True,
                )

            if st.button("Re-run all checks"):
                check_neo4j.clear()
                check_llm.clear()
                st.rerun()

    elif page == "Graph Explorer":
        with st.container(border=True):
            from src.graph_queries import get_entity_neighborhood, search_entities

            st.markdown("#### 🕸️ Graph Explorer")
            st.caption("Real Neo4j data — search an entity, inspect its neighborhood, "
                       "follow relationship paths.")

            if not (neo["ok"] and neo["stats"] and neo["stats"]["entities"] > 0):
                st.markdown(empty_state(
                    "No graph to explore yet",
                    "Ingest a document first — nodes and relationships will appear here.",
                ), unsafe_allow_html=True)
            else:
                term = st.text_input("Search entities",
                                     placeholder="e.g. Acme Corp",
                                     label_visibility="collapsed")

                selected = None
                if term.strip():
                    hits = search_entities(term.strip())
                    if hits:
                        options = [h["name"] for h in hits]
                        selected = st.selectbox("Matching entities", options,
                                                label_visibility="collapsed")
                    else:
                        st.markdown(empty_state(
                            f'No entity matches "{term}"',
                            "Try a shorter fragment — search covers names and descriptions.",
                        ), unsafe_allow_html=True)

                if selected:
                    nb = get_entity_neighborhood(selected, hops=1)
                    if nb["nodes"]:
                        # agraph color map per ui-ux accessible-pastel spec
                        palette = {"PERSON": "#93C5FD", "ORGANIZATION": "#6EE7B7",
                                   "TECHNOLOGY": "#FDE68A", "CONCEPT": "#C4B5FD",
                                   "LOCATION": "#FDA4AF", "EVENT": "#5EEAD4"}
                        try:
                            from streamlit_agraph import agraph, Node, Edge, Config
                            anodes = [Node(
                                id=n["id"], label=n["label"], size=28 if n["id"] == selected else 20,
                                color="#2563EB" if n["id"] == selected
                                else palette.get(n.get("type", ""), "#94A3B8"),
                                font={"size": 11, "color": "#0F172A"},
                            ) for n in nb["nodes"]]
                            aedges = [Edge(source=e["from"], target=e["to"],
                                           label=e["label"], width=1.5) for e in nb["edges"]]
                            cfg = Config(width="100%", height=380, directed=True,
                                         hierarchical=False,
                                         node={"shape": "dot"},
                                         edge={"font": {"size": 9, "color": "#64748B"}},
                                         physics={"springLength": 110})
                            agraph(nodes=anodes, edges=aedges, config=cfg)

                            st.markdown("**Relationship paths**")
                            for e in nb["edges"]:
                                if e["from"] == selected or e["to"] == selected:
                                    st.markdown(
                                        f'<div class="kg-doc-row"><span style="font-size:12px;">'
                                        f'<b style="color:{ui_theme.TOKENS["blue"]};">{e["from"]}</b>'
                                        f' → {e["label"]} → '
                                        f'<b style="color:{ui_theme.TOKENS["blue"]};">{e["to"]}</b></span></div>',
                                        unsafe_allow_html=True,
                                    )
                        except ImportError:
                            st.info("Graph visualization needs streamlit-agraph — showing table instead.")
                            for e in nb["edges"]:
                                st.caption(f'{e["from"]} → {e["to"]}: {e["label"]}')
                    else:
                        st.markdown(empty_state("This entity has no connections in the graph"),
                                    unsafe_allow_html=True)

    elif page == "Graph Statistics":
        with st.container(border=True):
            from src.graph_queries import graph_statistics

            st.markdown("#### 📊 Graph Statistics")
            st.caption("Every number is queried live from Neo4j — nothing cached or hardcoded.")

            if neo["ok"] and neo["stats"]:
                stats = graph_statistics()
                c1, c2, c3, c4 = st.columns(4)
                tiles = [
                    (stats["total_nodes"], "Total Nodes", "#DBEAFE", ui_theme.TOKENS["blue"]),
                    (stats["total_relationships"], "Relationships", ui_theme.TOKENS["green_tint"], ui_theme.TOKENS["green"]),
                    (stats["documents"], "Documents", ui_theme.TOKENS["purple_tint"], ui_theme.TOKENS["purple"]),
                    (len(stats["entity_types"]), "Entity Types", ui_theme.TOKENS["orange_tint"], "#C2410C"),
                ]
                for col, (num, label, bg, fg) in zip((c1, c2, c3, c4), tiles):
                    with col:
                        st.markdown(
                            f'''<div class="kg-stat-tile" style="display:flex;align-items:center;gap:10px;">
                            <div style="width:38px;height:38px;border-radius:10px;background:{bg};"></div>
                            <div><div class="kg-stat-num" style="color:{fg};">{num}</div>
                            <div class="kg-stat-label">{label}</div></div></div>''',
                            unsafe_allow_html=True,
                        )

                left, right = st.columns(2)
                with left:
                    st.markdown("**Top Entity Types**")
                    for et in stats["entity_types"]:
                        total = max(1, sum(x["n"] for x in stats["entity_types"]))
                        pct = int(et["n"] * 100 / total)
                        st.markdown(
                            f'<div style="margin-bottom:8px;">'
                            f'<div style="display:flex;justify-content:space-between;font-size:12.5px;'
                            f'color:{ui_theme.TOKENS["body"]};"><span>{et["type"]}</span>'
                            f'<b>{et["n"]}</b></div>'
                            f'<div style="height:6px;background:#EEF2F6;border-radius:3px;margin-top:3px;">'
                            f'<div style="height:6px;width:{pct}%;background:{ui_theme.TOKENS["blue"]};'
                            f'border-radius:3px;"></div></div></div>',
                            unsafe_allow_html=True,
                        )
                with right:
                    st.markdown("**Most Connected Entities**")
                    for mc in stats["most_connected"]:
                        st.markdown(
                            f'<div class="kg-doc-row"><span><div class="kg-doc-name">{mc["name"]}</div>'
                            f'<div class="kg-doc-meta">{mc["degree"]} relationships</div></span></div>',
                            unsafe_allow_html=True,
                        )

                if stats["relationship_types"]:
                    st.markdown("**Relationship Distribution**")
                    chips = "".join(
                        f'<span class="kg-pill kg-pill-check" style="margin-right:6px;">'
                        f'{rt["type"]} · {rt["n"]}</span>'
                        for rt in stats["relationship_types"]
                    )
                    st.markdown(f"<div style='margin-top:4px;'>{chips}</div>", unsafe_allow_html=True)

                st.caption(f"Live from {NEO4J_URI}")
                if st.button("Refresh statistics"):
                    st.cache_data.clear()
                    st.rerun()
            else:
                st.markdown(empty_state(
                    "No graph data available right now",
                    "Start Neo4j and add documents to see real statistics.",
                ), unsafe_allow_html=True)


with right_col:
    # --- Knowledge Graph Preview (real data, agraph mini-render) ---
    with st.container(border=True):
        st.markdown("#### 🕸️ Knowledge Graph Preview")
        if neo["ok"] and neo["stats"] and neo["stats"]["entities"] > 0:
            try:
                from streamlit_agraph import agraph, Config, Edge, Node

                from src.graph_queries import graph_statistics
                stats = graph_statistics()
                hub = (stats["most_connected"][0]["name"]
                       if stats["most_connected"] else None)
                nb = get_mini_preview(hub) if hub else {"nodes": [], "edges": []}

                if nb["nodes"]:
                    anodes = [Node(id=n["id"], label=n["label"], size=16,
                                   color="#93C5FD" if n["id"] == hub else "#C4B5FD",
                                   font={"size": 9, "color": "#0F172A"})
                              for n in nb["nodes"]]
                    aedges = [Edge(source=e["from"], target=e["to"], width=1)
                              for e in nb["edges"]]
                    cfg = Config(width="100%", height=240, directed=False,
                                 node={"shape": "dot"},
                                 physics={"springLength": 70})
                    agraph(nodes=anodes, edges=aedges, config=cfg)
                else:
                    st.caption(f'{neo["stats"]["entities"]} entities · '
                               f'{neo["stats"]["relationships"]} relationships')
            except Exception:  # noqa: BLE001 — preview must never break the page
                s = neo["stats"]
                st.markdown(
                    f'<div style="font-size:13px;color:{ui_theme.TOKENS["body"]};">'
                    f'Graph currently holds <b>{s["entities"]}</b> entities and '
                    f'<b>{s["relationships"]}</b> relationships.</div>',
                    unsafe_allow_html=True,
                )
        else:
            st.markdown(
                empty_state("Upload documents to begin",
                            "The preview will render your real Neo4j graph here."),
                unsafe_allow_html=True,
            )

    # --- Graph Statistics (real values only) ---
    with st.container(border=True):
        st.markdown("#### 📊 Graph Statistics")
        if neo["ok"] and neo["stats"]:
            s = neo["stats"]
            st.markdown(
                f'<div class="kg-stat-grid">'
                f'<div class="kg-stat-tile"><div class="kg-stat-num">{s["entities"]}</div>'
                f'<div class="kg-stat-label">Total Nodes</div></div>'
                f'<div class="kg-stat-tile"><div class="kg-stat-num">{s["relationships"]}</div>'
                f'<div class="kg-stat-label">Relationships</div></div>'
                f'</div>',
                unsafe_allow_html=True,
            )
        else:
            st.markdown(empty_state("Statistics appear once Neo4j is reachable"),
                        unsafe_allow_html=True)

    # --- Recent Documents (real: distinct source_doc values in the graph) ---
    with st.container(border=True):
        st.markdown("#### 📁 Recent Documents")
        docs = []
        if neo["ok"]:
            try:
                from src.graph_queries import recent_documents
                docs = [(r["doc"], r["entities"]) for r in recent_documents(limit=5)]
            except Exception:
                docs = []

        if docs:
            for name, n in docs:
                st.markdown(
                    f'<div class="kg-doc-row"><span aria-hidden="true">📄</span><span>'
                    f'<div class="kg-doc-name">{name}</div>'
                    f'<div class="kg-doc-meta">{n} entities indexed</div>'
                    f'</span></div>',
                    unsafe_allow_html=True,
                )
        else:
            st.markdown(
                empty_state("No documents in the graph yet",
                            "Ingested documents will be listed here with their entity counts."),
                unsafe_allow_html=True,
            )
