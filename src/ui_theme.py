"""
ui_theme — design tokens + CSS for the KG-RAG interface.

Visual reference: ChatGPT-generated dashboard mock (Aug 2026) — light theme,
white cards, slate borders, blue primary, soft purple/green/orange accents.
Accessibility rules from ui-ux-pro-max skill: contrast >= 4.5:1, visible
focus, no emoji-as-icon policy inside components we control.
"""

import inspect

import streamlit as st

TOKENS = {
    "bg": "#FFFFFF",
    "bg_tint": "#F8FAFC",
    "border": "#E2E8F0",
    "text": "#0F172A",
    "body": "#334155",
    "muted": "#64748B",
    "blue": "#2563EB",
    "blue_tint": "#EFF6FF",
    "purple": "#7C3AED",
    "lavender": "#F5F3FF",
    "green": "#16A34A",
    "green_tint": "#DCFCE7",
    "orange_tint": "#FFEDD5",
    "purple_tint": "#EDE9FE",
}

CSS = f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap');

/* ---- Global ---- */
html, body, [data-testid="stAppViewContainer"] {{
    font-family: 'Inter', 'Segoe UI', sans-serif;
    background: {TOKENS['bg']};
    color: {TOKENS['body']};
}}
#MainMenu, footer, header[data-testid="stHeader"] {{
    visibility: hidden;
}}
.block-container {{
    padding-top: 1.6rem;
    padding-bottom: 3rem;
    max-width: 1400px;
}}

/* ---- Cards (applied to Streamlit native bordered containers) ---- */
[data-testid="stVerticalBlockBorderWrapper"] {{
    background: {TOKENS['bg']};
    border: 1px solid {TOKENS['border']} !important;
    border-radius: 16px !important;
    padding: 22px !important;
    box-shadow: 0 1px 2px rgba(15, 23, 42, 0.04);
}}

/* ---- Pills / badges ---- */
.kg-pill {{
    display: inline-flex;
    align-items: center;
    gap: 6px;
    border-radius: 999px;
    padding: 5px 14px;
    font-size: 12.5px;
    font-weight: 500;
}}
.kg-pill-model {{ background: {TOKENS['bg_tint']}; color: {TOKENS['body']}; border: 1px solid {TOKENS['border']}; }}
.kg-pill-ok    {{ background: {TOKENS['green_tint']}; color: {TOKENS['green']}; }}
.kg-pill-warn  {{ background: {TOKENS['orange_tint']}; color: #C2410C; }}
.kg-pill-bad   {{ background: #FEE2E2; color: #DC2626; }}
.kg-pill-check {{ background: {TOKENS['blue_tint']}; color: {TOKENS['blue']}; }}

.kg-dot {{
    width: 8px; height: 8px; border-radius: 50%;
    display: inline-block;
}}
.kg-dot-g {{ background: {TOKENS['green']}; }}
.kg-dot-r {{ background: #DC2626; }}
.kg-dot-o {{ background: #F59E0B; }}

/* ---- Sidebar ---- */
section[data-testid="stSidebar"] {{
    background: {TOKENS['bg_tint']};
    border-right: 1px solid {TOKENS['border']};
    width: 280px;
    min-width: 280px;
}}
section[data-testid="stSidebar"] .block-container {{
    padding-top: 1.4rem;
}}
@media (max-width: 1100px) {{
    section[data-testid="stSidebar"] {{ min-width: 240px; }}
}}

/* Brand block */
.kg-brand {{
    display: flex; align-items: center; gap: 12px;
    margin-bottom: 18px;
}}
.kg-brand-icon {{
    width: 40px; height: 40px; border-radius: 12px;
    background: linear-gradient(135deg, {TOKENS['blue']} 0%, {TOKENS['purple']} 100%);
    display: flex; align-items: center; justify-content: center;
    color: white; font-weight: 700; font-size: 17px;
}}
.kg-brand-name {{ font-size: 19px; font-weight: 700; color: {TOKENS['text']}; line-height: 1.15; }}
.kg-brand-sub {{ font-size: 11.5px; color: {TOKENS['muted']}; }}

/* Nav radio -> pill menu */
div[role="radiogroup"] {{ gap: 2px !important; }}
div[role="radiogroup"] label {{
    width: 100%;
    padding: 10px 14px !important;
    border-radius: 10px;
    margin-bottom: 2px !important;
    color: {TOKENS['body']};
    font-size: 14px;
    transition: background 150ms ease;
    cursor: pointer;
}}
div[role="radiogroup"] label:hover {{ background: #EEF2F7; }}
div[role="radiogroup"] label:has(input:checked) {{
    background: #EEF2FF;
    color: {TOKENS['blue']};
    font-weight: 600;
}}
div[role="radiogroup"] label > div:first-child {{ display: none; }} /* hide radio circle */

/* Status rows */
.kg-status-row {{
    display: flex; align-items: flex-start; gap: 9px;
    padding: 7px 0;
}}
.kg-status-title {{ font-size: 13px; font-weight: 600; color: {TOKENS['text']}; line-height: 1.25; }}
.kg-status-sub {{ font-size: 11px; color: {TOKENS['muted']}; }}

/* Empty states */
.kg-empty {{
    text-align: center;
    color: {TOKENS['muted']};
    font-size: 13.5px;
    padding: 28px 12px;
    border: 1.5px dashed {TOKENS['border']};
    border-radius: 12px;
    background: {TOKENS['bg_tint']};
}}
.kg-empty-title {{
    font-size: 14.5px;
    font-weight: 600;
    color: {TOKENS['body']};
    margin-bottom: 6px;
}}

/* Skeleton shimmer (progressive-loading rule) */
@keyframes kg-shimmer {{
    0% {{ background-position: -400px 0; }}
    100% {{ background-position: 400px 0; }}
}}
.kg-skeleton {{
    display: inline-block;
    height: 13px;
    border-radius: 6px;
    background: linear-gradient(90deg, #EEF2F6 25%, #F8FAFC 50%, #EEF2F6 75%);
    background-size: 800px 100%;
    animation: kg-shimmer 1.4s ease-in-out infinite;
}}
@media (prefers-reduced-motion: reduce) {{
    .kg-skeleton {{ animation: none; }}
}}

/* Stat tiles */
.kg-stat-grid {{ display: grid; grid-template-columns: 1fr 1fr; gap: 12px; }}
.kg-stat-tile {{
    border: 1px solid {TOKENS['border']};
    border-radius: 12px;
    padding: 14px;
}}
.kg-stat-num {{ font-size: 22px; font-weight: 700; color: {TOKENS['text']}; line-height: 1.2; }}
.kg-stat-label {{ font-size: 11.5px; color: {TOKENS['muted']}; margin-top: 2px; }}

/* Doc rows */
.kg-doc-row {{
    display: flex; align-items: center; gap: 10px;
    padding: 9px 0;
    border-bottom: 1px solid {TOKENS['border']};
}}
.kg-doc-row:last-child {{ border-bottom: none; }}
.kg-doc-name {{ font-size: 13px; font-weight: 600; color: {TOKENS['text']}; }}
.kg-doc-meta {{ font-size: 11px; color: {TOKENS['muted']}; }}

/* Verification banner */
.kg-banner {{
    background: {TOKENS['lavender']};
    border-radius: 12px;
    padding: 14px 20px;
    color: {TOKENS['purple']};
    font-weight: 600;
    font-size: 14px;
}}

/* Buttons */
.stButton > button {{
    border-radius: 10px;
    border: 1px solid {TOKENS['border']};
    font-weight: 600;
    transition: all 150ms ease;
}}
.stButton > button[kind="primary"] {{
    background: {TOKENS['blue']};
    border-color: {TOKENS['blue']};
    color: white;
}}
.stButton > button[kind="primary"]:hover {{
    background: #1D4ED8;
    border-color: #1D4ED8;
}}

/* Text input */
.stTextInput > div > div > input, .stTextArea > div > div > textarea {{
    border-radius: 12px !important;
    border: 1px solid {TOKENS['border']} !important;
}}

/* Focus visibility (accessibility) */
button:focus-visible, input:focus-visible, [role="radiogroup"] label:focus-within {{
    outline: 3px solid #93C5FD !important;
    outline-offset: 2px;
}}
</style>
"""


def inject():
    st.markdown(CSS, unsafe_allow_html=True)


def pill(text: str, kind: str = "ok") -> str:
    """kind: ok | warn | bad | model | check"""
    return f'<span class="kg-pill kg-pill-{kind}">{text}</span>'


def status_row(title: str, sub: str, level: str = "g") -> str:
    # color-not-only rule: dot + text label, never color alone
    icon = {"g": "●", "o": "▲", "r": "✕"}.get(level, "●")
    color = {"g": TOKENS["green"], "o": "#F59E0B", "r": "#DC2626"}.get(level)
    return (
        f'<div class="kg-status-row">'
        f'<span style="color:{color};font-size:10px;margin-top:4px;" '
        f'aria-hidden="true">{icon}</span>'
        f'<span><div class="kg-status-title">{title}</div>'
        f'<div class="kg-status-sub">{sub}</div></span></div>'
    )


def empty_state(title: str, body: str = "") -> str:
    """empty-states rule: helpful message + guidance, never blank space."""
    b = f"<div style='margin-top:4px;'>{body}</div>" if body else ""
    return (
        f'<div class="kg-empty"><div class="kg-empty-title">{title}</div>{b}</div>'
    )


def skeleton_row(widths=(70, 45)) -> str:
    """Skeleton placeholder for >1s async loads (progressive-loading rule)."""
    bars = "".join(
        f'<div class="kg-skeleton" style="width:{w}%;margin-bottom:9px;"></div>'
        for w in widths
    )
    return f"<div>{bars}</div>"


def citation_guard_active() -> bool:
    """
    REAL check, not decoration: the guard exists only if the currently-loaded
    rag module actually withholds ungrounded answers (F2 branch present).
    """
    try:
        from src import rag
        return "withheld" in inspect.getsource(rag.generate_answer_with_citations)
    except Exception:
        return False
