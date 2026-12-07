"""
BlogForge AI - Streamlit front end for the multi-agent blog writer.

Run from the project root:   uv run streamlit run app.py
"""
# =============================================================================
# 1. IMPORTS AND CONFIGURATION
# =============================================================================
import html
import json
import os
import re
import time
from datetime import datetime
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path

import streamlit as st
import streamlit.components.v1 as components
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")  # Load environment before importing backend modules.

# Groq retired llama-3.3-70b-versatile. Use a currently supported model unless
# the user has already configured another model in .env. Also replace the old ID
# automatically so an outdated .env value does not keep breaking the app.
DEFAULT_GROQ_MODEL = "openai/gpt-oss-120b"
if not os.getenv("GROQ_MODEL") or os.getenv("GROQ_MODEL") == "llama-3.3-70b-versatile":
    os.environ["GROQ_MODEL"] = DEFAULT_GROQ_MODEL

from backend.agents import get_llm      # noqa: E402  (after load_dotenv on purpose)
from backend.graph import build_graph   # noqa: E402
from backend.tools import search_web    # noqa: E402

APP_NAME = "BlogForge AI"
GENERATED_DIR = BASE_DIR / "generated_blogs"
GENERATED_DIR.mkdir(exist_ok=True)

PAGES = ["Studio", "Workspace", "History", "Settings"]
PAGE_ICONS = {"Studio": "✦", "Workspace": "▤", "History": "◷", "Settings": "⚙"}

AUDIENCES = ["Beginners", "Students", "Professionals", "Developers", "General readers"]
TONES = ["Professional", "Conversational", "Technical", "Educational", "Friendly", "Persuasive"]
EXAMPLE_TOPICS = [
    "How retrieval-augmented generation works",
    "A beginner's guide to Docker containers",
    "Why sleep matters for learning",
    "Getting started with personal budgeting",
]

# Pipeline stages. The keys match the node names in backend/graph.py.
STAGES = [
    ("planner", "Planner Agent", "Designs the article outline"),
    ("researcher", "Researcher Agent", "Searches the web with Tavily and summarises findings"),
    ("writer", "Writer Agents", "Write every section in parallel"),
    ("finalize", "Finalizer Agent", "Orders the sections and assembles the article"),
]
STATUS_LABELS = {
    "waiting": "Waiting", "running": "Running", "completed": "Completed",
    "failed": "Failed", "skipped": "Skipped",
}
MAX_CONCURRENCY = 3  # limits parallel writer calls to be gentle on Groq rate limits

# =============================================================================
# 2. PAGE CONFIGURATION
# =============================================================================
st.set_page_config(page_title=APP_NAME, page_icon="✦", layout="wide",
                   initial_sidebar_state="expanded")

# =============================================================================
# 3. CUSTOM CSS
# =============================================================================
CSS = """
@import url('https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;500;600;700;800&family=Source+Serif+4:opsz,wght@8..60,400;8..60,600&display=swap');
:root{
  --bg:#0A0F1C; --panel:#111829; --panel2:#18213A; --line:rgba(148,163,184,.16);
  --text:#E6E9F2; --muted:#8D97B0; --violet:#8B7CFF; --teal:#35D6C4;
  --ok:#34D399; --warn:#FBBF24; --bad:#F87171;
}
.stApp{
  background:
    radial-gradient(1100px 560px at 88% -12%, rgba(139,124,255,.17), transparent 60%),
    radial-gradient(900px 500px at -10% 0%, rgba(53,214,196,.08), transparent 55%),
    var(--bg);
  font-family:'Plus Jakarta Sans',system-ui,-apple-system,'Segoe UI',sans-serif;
  color:var(--text);
}
header[data-testid="stHeader"]{background:transparent;}
.block-container{padding-top:2.2rem;padding-bottom:4rem;max-width:1180px;}
h1,h2,h3,h4{font-family:inherit;letter-spacing:-.015em;}

/* Sidebar */
section[data-testid="stSidebar"]{background:#0C1222;border-right:1px solid var(--line);}
.brand{display:flex;align-items:center;gap:.65rem;margin:.2rem 0 .1rem;}
.brand-mark{width:34px;height:34px;border-radius:10px;display:grid;place-items:center;
  background:linear-gradient(135deg,var(--violet),var(--teal));color:#0A0F1C;font-weight:800;}
.brand-name{font-weight:800;font-size:1.15rem;letter-spacing:-.02em;}
.brand-sub{color:var(--muted);font-size:.82rem;margin-bottom:1rem;}
.side-label{color:var(--muted);font-size:.8rem;font-weight:600;margin:1.1rem 0 .35rem;}
.pill{display:inline-flex;align-items:center;gap:.4rem;border-radius:999px;padding:.18rem .65rem;
  font-size:.78rem;font-weight:600;border:1px solid var(--line);background:var(--panel);}
.dot{width:7px;height:7px;border-radius:50%;background:var(--muted);}
.pill.ok .dot{background:var(--ok);} .pill.bad .dot{background:var(--bad);}
.row{display:flex;justify-content:space-between;align-items:center;margin:.3rem 0;font-size:.86rem;}

/* Buttons and inputs (full width without relying on version-specific arguments) */
.stButton>button,.stDownloadButton>button{
  width:100%;border-radius:12px;border:1px solid var(--line);background:var(--panel);
  color:var(--text);font-weight:600;padding:.55rem 1rem;transition:border-color .15s,background .15s;}
.stButton>button:hover,.stDownloadButton>button:hover{border-color:var(--violet);background:var(--panel2);color:#fff;}
.stButton>button[kind="primary"],button[data-testid="stBaseButton-primary"]{
  background:linear-gradient(135deg,#7C6CF5,#2FB8B0);border:0;color:#fff;
  box-shadow:0 8px 24px -10px rgba(124,108,245,.8);}
.stButton>button[kind="primary"]:hover,button[data-testid="stBaseButton-primary"]:hover{filter:brightness(1.1);}
.stButton>button:disabled{opacity:.45;}
.stTextArea textarea,.stTextInput input,div[data-baseweb="select"]>div{
  border-radius:12px !important;background:var(--panel) !important;border-color:var(--line) !important;}
.stTextArea textarea{font-size:1rem;line-height:1.55;}

/* Cards */
.hero{padding:1.6rem 1.8rem;border-radius:20px;border:1px solid var(--line);margin-bottom:1.1rem;
  background:linear-gradient(135deg,rgba(139,124,255,.14),rgba(53,214,196,.05) 60%,rgba(17,24,41,.4));}
.hero h1{font-size:2.1rem;font-weight:800;margin:0 0 .4rem;}
.hero p{color:var(--muted);margin:0;max-width:62ch;line-height:1.6;}
.stat{border:1px solid var(--line);background:var(--panel);border-radius:16px;padding:.95rem 1.1rem;}
.stat .k{color:var(--muted);font-size:.82rem;} .stat .v{font-size:1.35rem;font-weight:700;margin-top:.15rem;word-break:break-word;}
.card{border:1px solid var(--line);background:var(--panel);border-radius:16px;padding:1rem 1.15rem;margin-bottom:.5rem;}
.card .t{font-weight:700;line-height:1.35;} .card .m{color:var(--muted);font-size:.82rem;margin-top:.3rem;}
.chip{display:inline-block;border:1px solid var(--line);border-radius:999px;padding:.12rem .65rem;
  margin:.15rem .3rem .15rem 0;font-size:.78rem;color:var(--muted);background:var(--panel);}
.st-key-config_panel{border:1px solid var(--line);background:rgba(17,24,41,.7);border-radius:20px;padding:1.3rem 1.4rem;}
.section-title{font-size:1.05rem;font-weight:700;margin:1.6rem 0 .6rem;}

/* Agent workflow */
.overall{height:6px;border-radius:99px;background:var(--panel2);overflow:hidden;margin:.2rem 0 1rem;}
.overall span{display:block;height:100%;background:linear-gradient(90deg,var(--violet),var(--teal));transition:width .4s;}
.pipeline{display:grid;grid-template-columns:repeat(auto-fit,minmax(215px,1fr));gap:.8rem;}
.stage{border:1px solid var(--line);border-left:3px solid var(--muted);background:var(--panel);
  border-radius:16px;padding:.95rem 1.05rem;}
.stage.running{border-left-color:var(--violet);background:linear-gradient(180deg,rgba(139,124,255,.12),var(--panel));animation:pulse 1.8s ease-in-out infinite;}
.stage.completed{border-left-color:var(--ok);}
.stage.failed{border-left-color:var(--bad);background:rgba(248,113,113,.08);}
.stage.skipped{opacity:.6;border-left-style:dashed;}
.stage-top{display:flex;justify-content:space-between;align-items:center;margin-bottom:.5rem;}
.stage-num{width:24px;height:24px;border-radius:8px;background:var(--panel2);display:grid;place-items:center;font-size:.78rem;font-weight:700;}
.badge{font-size:.74rem;font-weight:700;padding:.12rem .6rem;border-radius:99px;background:var(--panel2);color:var(--muted);}
.badge.running{background:rgba(139,124,255,.2);color:#B9B0FF;} .badge.completed{background:rgba(52,211,153,.16);color:var(--ok);}
.badge.failed{background:rgba(248,113,113,.18);color:var(--bad);}
.stage-name{font-weight:700;} .stage-desc{color:var(--muted);font-size:.82rem;margin:.2rem 0 .5rem;line-height:1.4;}
.stage-detail{font-size:.84rem;}
.bar{height:5px;border-radius:99px;background:var(--panel2);margin:.2rem 0 .5rem;overflow:hidden;}
.bar span{display:block;height:100%;background:var(--violet);transition:width .3s;}
.outline{margin-top:1rem;border:1px solid var(--line);border-radius:16px;padding:.8rem 1.1rem;background:var(--panel);}
.outline .o{padding:.22rem 0;font-size:.9rem;color:var(--muted);} .outline .o.done{color:var(--text);}
@keyframes pulse{0%,100%{box-shadow:0 0 0 0 rgba(139,124,255,.0);}50%{box-shadow:0 0 0 4px rgba(139,124,255,.16);}}
@media (prefers-reduced-motion:reduce){.stage.running{animation:none;} *{transition:none !important;}}

/* Reading experience */
[class*="st-key-reader"]{border:1px solid var(--line);background:rgba(17,24,41,.65);border-radius:20px;padding:2rem clamp(1rem,4vw,3rem);}
[class*="st-key-reader"] .stMarkdown{font-family:'Source Serif 4',Georgia,serif;font-size:1.1rem;line-height:1.8;max-width:72ch;margin:0 auto;}
[class*="st-key-reader"] h1,[class*="st-key-reader"] h2,[class*="st-key-reader"] h3{font-family:'Plus Jakarta Sans',sans-serif;line-height:1.25;}
[class*="st-key-reader"] h1{font-size:2.2rem;font-weight:800;margin-bottom:1rem;}
[class*="st-key-reader"] h2{font-size:1.5rem;margin-top:2rem;}
[class*="st-key-reader"] a{color:var(--teal);}
"""


def inject_css():
    st.markdown(f"<style>{CSS}</style>", unsafe_allow_html=True)


# =============================================================================
# 4. SESSION STATE
# =============================================================================
def init_session_state():
    """Create every key once so reruns never lose the generated blog."""
    defaults = {
        "nav_page": "Studio",
        "nav_request": None,      # page to switch to on the next run (applied before widgets exist)
        "current_blog": None,     # dict describing the blog shown in the Workspace
        "pending_job": None,      # job waiting to be executed
        "last_job": None,         # last job config, used by "Try again"
        "last_error": None,       # {"title", "advice", "details"}
        "workflow": None,         # workflow state of the latest run
        "confirm_delete": None,   # stem of the blog awaiting delete confirmation
        "auto_save": True,
        "topic_input": "",
        "audience": "General readers",
        "tone": "Professional",
        "use_research": bool(os.getenv("TAVILY_API_KEY")),
    }
    for key, value in defaults.items():
        st.session_state.setdefault(key, value)
    if st.session_state.nav_request:
        st.session_state.nav_page = st.session_state.nav_request
        st.session_state.nav_request = None


def goto(page):
    """Request a page change. Safe to call from callbacks and normal code."""
    st.session_state.nav_request = page


def flash(kind, message):
    st.session_state["flash"] = (kind, message)


def show_flash():
    item = st.session_state.pop("flash", None)
    if item:
        getattr(st, item[0])(item[1])


@st.cache_resource(show_spinner=False)
def get_graph():
    """Compile the LangGraph workflow once per server process."""
    return build_graph()


# =============================================================================
# 5. HELPER FUNCTIONS
# =============================================================================
def esc(text):
    return html.escape(str(text if text is not None else ""))


def has_key(name):
    return bool(os.getenv(name))


def get_model_name():
    """Ask the backend for the model it will use; never duplicate LLM setup here."""
    try:
        llm = get_llm()
        return getattr(llm, "model_name", None) or getattr(llm, "model", "unknown")
    except Exception:
        return os.getenv("GROQ_MODEL", DEFAULT_GROQ_MODEL)


def pkg_version(name):
    try:
        return version(name)
    except PackageNotFoundError:
        return "not installed"


def slugify(text):
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:60] or "blog"


def extract_title(markdown, fallback=""):
    for line in markdown.splitlines():
        if line.startswith("# "):
            return line[2:].strip()
    return fallback


def word_count(markdown):
    return len(re.findall(r"\w+", markdown))


def markdown_to_text(md):
    """Light Markdown -> plain text conversion for the .txt download."""
    t = re.sub(r"```[a-zA-Z]*\n?", "", md)
    t = re.sub(r"^#{1,6}\s*", "", t, flags=re.M)
    t = re.sub(r"^\s*\*\s+", "- ", t, flags=re.M)
    t = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", r"\1 (\2)", t)
    return re.sub(r"(\*\*|__|\*|`)", "", t)


def extract_sources(research_notes):
    """Read URLs from the Researcher's own "Source References" section (no invention)."""
    match = re.search(r"##\s*Source References(.*?)(?=\n##\s|\Z)", research_notes or "", re.S | re.I)
    section = match.group(1) if match else ""
    sources, seen = [], set()
    for line in section.splitlines():
        for url in re.findall(r"https?://[^\s)\]>]+", line):
            url = url.rstrip(".,;")
            if url not in seen:
                seen.add(url)
                title = re.sub(r"https?://\S+", "", line).strip(" -*•:[]()\t") or url
                sources.append({"title": title, "url": url})
    return sources


def friendly_error(exc):
    """Translate common failures into a title and a fix the user can act on."""
    low = str(exc).lower()
    if "groq_api_key is missing" in low:
        return "Groq API key missing", "Add GROQ_API_KEY to your .env file and restart the app."
    if "tavily_api_key is missing" in low:
        return "Tavily API key missing", "Add TAVILY_API_KEY to .env, or turn off web research."
    if "rate limit" in low or "429" in low:
        return "Rate limit reached", "Groq is limiting requests. Wait a minute and try again, or choose a shorter blog."
    if "401" in low or "invalid api key" in low or "authentication" in low or "unauthorized" in low:
        return "API key rejected", "A provider rejected the key. Check the keys in .env and restart the app."
    if "connection" in low or "timeout" in low or "timed out" in low:
        return "Network problem", "The app could not reach an API. Check your internet connection and try again."
    return "Generation failed", "The workflow stopped unexpectedly. Open the technical details below."


# ---- Saved blogs (files in generated_blogs/) --------------------------------
def save_blog(blog):
    """Write <stem>.md plus a small <stem>.json with settings and sources."""
    stem = f"{datetime.now():%Y%m%d-%H%M%S}_{slugify(blog['title'])}"
    (GENERATED_DIR / f"{stem}.md").write_text(blog["markdown"], encoding="utf-8")
    meta_keys = ("title", "topic", "audience", "tone", "use_research",
                 "model", "created", "duration_s", "sources", "research_notes", "outline")
    meta = {k: blog.get(k) for k in meta_keys}
    (GENERATED_DIR / f"{stem}.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    return stem


def _safe_stem(stem):
    return stem if stem and Path(stem).name == stem else None


def list_blogs():
    """Return saved blogs, newest first, based on real .md files."""
    items = []
    for path in GENERATED_DIR.glob("*.md"):
        try:
            head = path.read_text(encoding="utf-8")[:2000]
        except OSError:
            continue
        items.append({
            "stem": path.stem,
            "title": extract_title(head, path.stem),
            "modified": path.stat().st_mtime,
        })
    return sorted(items, key=lambda b: b["modified"], reverse=True)


def load_blog(stem):
    stem = _safe_stem(stem)
    if not stem:
        raise ValueError("Invalid blog name.")
    markdown = (GENERATED_DIR / f"{stem}.md").read_text(encoding="utf-8")
    meta = {}
    meta_path = GENERATED_DIR / f"{stem}.json"
    if meta_path.exists():
        try:
            meta = json.loads(meta_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            meta = {}
    title = extract_title(markdown, meta.get("title") or stem)
    return {
        "title": title, "markdown": markdown, "topic": meta.get("topic") or title,
        "audience": meta.get("audience") or "Unknown", "tone": meta.get("tone") or "Unknown",
        "use_research": bool(meta.get("use_research")),
        "model": meta.get("model") or "Unknown",
        "created": meta.get("created"), "duration_s": meta.get("duration_s"),
        "sources": meta.get("sources") or [], "research_notes": meta.get("research_notes") or "",
        "outline": meta.get("outline") or [], "saved_stem": stem, "workflow": None,
    }


def delete_blog(stem):
    stem = _safe_stem(stem)
    if not stem:
        return
    for ext in (".md", ".json"):
        (GENERATED_DIR / f"{stem}{ext}").unlink(missing_ok=True)


def format_time(timestamp):
    return datetime.fromtimestamp(timestamp).strftime("%d %b %Y, %H:%M")


# ---- Callbacks ---------------------------------------------------------------
def cb_new_blog():
    st.session_state.topic_input = ""
    st.session_state.last_error = None
    st.session_state.workflow = None
    goto("Studio")


def cb_open_blog(stem):
    try:
        st.session_state.current_blog = load_blog(stem)
        goto("Workspace")
    except (OSError, ValueError):
        flash("error", "That blog could not be opened. The file may have been moved or deleted.")


def cb_set_topic(topic):
    st.session_state.topic_input = topic


def cb_queue_job(job):
    """Queue one generation. The job is consumed once, which prevents duplicate runs."""
    if st.session_state.pending_job:
        return
    st.session_state.pending_job = job
    st.session_state.last_job = job
    st.session_state.last_error = None
    goto("Studio")


def cb_generate():
    topic = st.session_state.topic_input.strip()
    if len(topic) < 8:
        flash("warning", "Describe your topic in at least a few words.")
        return
    cb_queue_job({
        "topic": topic,
        "audience": st.session_state.audience,
        "tone": st.session_state.tone,
        "use_research": bool(st.session_state.use_research and has_key("TAVILY_API_KEY")),
    })


def cb_save_current():
    blog = st.session_state.current_blog
    try:
        blog["saved_stem"] = save_blog(blog)
        flash("success", "Saved to the generated_blogs folder.")
    except OSError as exc:
        flash("error", f"Could not save the blog: {exc}")


def cb_ask_delete(stem):
    st.session_state.confirm_delete = stem


def cb_cancel_delete():
    st.session_state.confirm_delete = None


def cb_confirm_delete(stem):
    try:
        delete_blog(stem)
        blog = st.session_state.current_blog
        if blog and blog.get("saved_stem") == stem:
            blog["saved_stem"] = None
        flash("success", "Blog deleted.")
    except OSError as exc:
        flash("error", f"Could not delete the blog: {exc}")
    st.session_state.confirm_delete = None


# ---- Small HTML builders -----------------------------------------------------
def pill(label, ok, ok_text="Configured", bad_text="Missing"):
    cls = "ok" if ok else "bad"
    return (f'<div class="row"><span>{esc(label)}</span>'
            f'<span class="pill {cls}"><span class="dot"></span>{ok_text if ok else bad_text}</span></div>')


def chips(items):
    return "".join(f'<span class="chip">{esc(i)}</span>' for i in items if i)


def stat_card(label, value):
    return f'<div class="stat"><div class="k">{esc(label)}</div><div class="v">{esc(value)}</div></div>'


# =============================================================================
# 6. SIDEBAR
# =============================================================================
def render_sidebar(busy):
    with st.sidebar:
        st.markdown(
            f'<div class="brand"><div class="brand-mark">B</div><div class="brand-name">{APP_NAME}</div></div>'
            '<div class="brand-sub">Multi-Agent AI Blog Writer</div>', unsafe_allow_html=True)
        st.button("New blog", type="primary", key="btn_new", on_click=cb_new_blog, disabled=busy)
        st.radio("Navigate", PAGES, key="nav_page", label_visibility="collapsed", disabled=busy,
                 format_func=lambda p: f"{PAGE_ICONS[p]}  {p}")

        recent = list_blogs()[:5]
        st.markdown('<div class="side-label">Recent blogs</div>', unsafe_allow_html=True)
        if not recent:
            st.caption("Saved blogs will appear here.")
        for blog in recent:
            label = blog["title"] if len(blog["title"]) <= 34 else blog["title"][:33] + "…"
            st.button(label, key=f"side_{blog['stem']}", on_click=cb_open_blog,
                      args=(blog["stem"],), disabled=busy)

        st.markdown('<div class="side-label">Model</div>', unsafe_allow_html=True)
        st.caption(f"Groq · {get_model_name()}")
        st.markdown('<div class="side-label">API connections</div>', unsafe_allow_html=True)
        st.markdown(pill("Groq", has_key("GROQ_API_KEY")) + pill("Tavily", has_key("TAVILY_API_KEY")),
                    unsafe_allow_html=True)
        st.caption("Configured means a key is present in .env. Use Settings to test it.")
        with st.expander("About"):
            st.write("BlogForge AI runs a LangGraph workflow: a planner outlines the article, "
                     "an optional researcher searches the web, writers draft each section in "
                     "parallel, and a finalizer assembles the result.")


# =============================================================================
# 7. AGENT WORKFLOW DISPLAY
# =============================================================================
def new_workflow(use_research):
    stages = {key: {"status": "waiting", "detail": "Not started"} for key, _, _ in STAGES}
    stages["writer"].update(done=0, total=0)
    if not use_research:
        stages["researcher"] = {"status": "skipped", "detail": "Web research is turned off"}
    return {"stages": stages, "outline": [], "done_headings": []}


def set_stage(wf, key, status, detail):
    wf["stages"][key]["status"] = status
    wf["stages"][key]["detail"] = detail


def overall_fraction(wf):
    stages = wf["stages"]
    active = [k for k in stages if stages[k]["status"] != "skipped"]
    total = 0.0
    for key in active:
        s = stages[key]
        if s["status"] == "completed":
            total += 1
        elif key == "writer" and s.get("total"):
            total += s.get("done", 0) / s["total"]
    return total / len(active) if active else 0.0


def workflow_html(wf):
    cards = []
    for index, (key, name, desc) in enumerate(STAGES, start=1):
        s = wf["stages"][key]
        bar = ""
        if key == "writer" and s.get("total"):
            pct = int(100 * s.get("done", 0) / s["total"])
            bar = f'<div class="bar"><span style="width:{pct}%"></span></div>'
        cards.append(
            f'<div class="stage {s["status"]}"><div class="stage-top"><span class="stage-num">{index}</span>'
            f'<span class="badge {s["status"]}">{STATUS_LABELS[s["status"]]}</span></div>'
            f'<div class="stage-name">{name}</div><div class="stage-desc">{esc(desc)}</div>{bar}'
            f'<div class="stage-detail">{esc(s["detail"])}</div></div>')
    outline = ""
    if wf.get("outline"):
        rows = "".join(
            f'<div class="o {"done" if h in wf["done_headings"] else ""}">'
            f'{"✓" if h in wf["done_headings"] else "○"}&nbsp; {esc(h)}</div>' for h in wf["outline"])
        outline = f'<div class="outline"><b>Outline from the Planner</b>{rows}</div>'
    pct = int(100 * overall_fraction(wf))
    return (f'<div class="overall"><span style="width:{pct}%"></span></div>'
            f'<div class="pipeline">{"".join(cards)}</div>{outline}')


def render_workflow(wf):
    st.markdown(workflow_html(wf), unsafe_allow_html=True)


# =============================================================================
# 8. BLOG GENERATION
# =============================================================================
def apply_update(wf, acc, node, update, job):
    """Translate one confirmed LangGraph node update into UI state.

    A stage is marked Completed only when its node has returned. "Running" is
    inferred: it is the stage that LangGraph starts right after the confirmed one.
    """
    if node not in wf["stages"] or not isinstance(update, dict):
        return
    if node == "planner":
        acc["outline"] = update.get("outline", [])
        wf["outline"] = acc["outline"]
        wf["stages"]["writer"]["total"] = len(acc["outline"])
        set_stage(wf, "planner", "completed", f"{len(acc['outline'])} sections planned")
        if job["use_research"]:
            set_stage(wf, "researcher", "running", "Searching the web and summarising…")
        else:
            set_stage(wf, "writer", "running", f"0 of {len(acc['outline'])} sections written")
    elif node == "researcher":
        acc["research_notes"] = update.get("research_notes", "")
        acc["sources"] = extract_sources(acc["research_notes"])
        set_stage(wf, "researcher", "completed", f"{len(acc['sources'])} sources found")
        set_stage(wf, "writer", "running", f"0 of {len(acc['outline'])} sections written")
    elif node == "writer":
        for section in update.get("completed_sections", []):
            acc["sections"].append(section)
            wf["done_headings"].append(section.get("heading"))
        done, total = len(acc["sections"]), len(acc["outline"])
        wf["stages"]["writer"]["done"] = done
        if done >= total:
            set_stage(wf, "writer", "completed", f"{done} of {total} sections written")
            set_stage(wf, "finalize", "running", "Assembling the article…")
        else:
            set_stage(wf, "writer", "running", f"{done} of {total} sections written")
    elif node == "finalize":
        acc["final_blog"] = update.get("final_blog", "")
        if wf["stages"]["writer"]["status"] != "completed":
            set_stage(wf, "writer", "completed", "All sections written")
        set_stage(wf, "finalize", "completed", "Article assembled")


def fail_active_stage(wf, exc):
    detail = "Stopped by an error"
    for key, _, _ in STAGES:
        if wf["stages"][key]["status"] == "running":
            set_stage(wf, key, "failed", detail)
            return
    for key, _, _ in STAGES:  # nothing was running: fail the first unfinished stage
        if wf["stages"][key]["status"] == "waiting":
            set_stage(wf, key, "failed", detail)
            return


def run_generation(job, paint):
    """Stream the real LangGraph run and update the UI after every node update."""
    wf = new_workflow(job["use_research"])
    st.session_state.workflow = wf
    acc = {"outline": [], "research_notes": "", "sources": [], "sections": [], "final_blog": ""}
    started = time.time()
    initial_state = {
        "topic": job["topic"], "audience": job["audience"], "tone": job["tone"],
        "use_research": job["use_research"],
    }
    set_stage(wf, "planner", "running", "Drafting the outline…")
    paint(wf)
    try:
        stream = get_graph().stream(initial_state, config={"max_concurrency": MAX_CONCURRENCY},
                                    stream_mode="updates")
        for chunk in stream:
            for node, update in chunk.items():
                apply_update(wf, acc, node, update, job)
            paint(wf)
        if not acc["final_blog"].strip():
            raise RuntimeError("The workflow finished without returning a blog.")
    except Exception as exc:  # noqa: BLE001 - surfaced to the user below
        fail_active_stage(wf, exc)
        paint(wf)
        return None, exc

    markdown = acc["final_blog"]
    return {
        "title": extract_title(markdown, job["topic"]), "markdown": markdown,
        "topic": job["topic"], "audience": job["audience"], "tone": job["tone"],
        "use_research": job["use_research"],
        "model": get_model_name(), "created": datetime.now().isoformat(timespec="seconds"),
        "duration_s": round(time.time() - started, 1), "sources": acc["sources"],
        "research_notes": acc["research_notes"], "outline": acc["outline"],
        "saved_stem": None, "workflow": wf,
    }, None


def render_generation_view():
    job = st.session_state.pending_job
    st.session_state.pending_job = None  # consume once: a rerun cannot start a duplicate run
    st.markdown(
        f'<div class="hero"><h1>Writing your blog</h1><p>{esc(job["topic"])}</p></div>',
        unsafe_allow_html=True)
    st.caption("Navigation is locked while the agents work. Keep this tab open.")
    placeholder = st.empty()

    def paint(wf):
        placeholder.markdown(workflow_html(wf), unsafe_allow_html=True)

    blog, error = run_generation(job, paint)
    if error:
        title, advice = friendly_error(error)
        st.session_state.last_error = {"title": title, "advice": advice,
                                       "details": f"{type(error).__name__}: {error}"}
    else:
        st.session_state.current_blog = blog
        if st.session_state.auto_save:
            try:
                blog["saved_stem"] = save_blog(blog)
            except OSError as exc:
                flash("warning", f"The blog was generated but could not be saved: {exc}")
        goto("Workspace")
    st.rerun()


# =============================================================================
# 9. DASHBOARD (STUDIO) AND BLOG CONFIGURATION
# =============================================================================
def render_error_panel():
    err = st.session_state.last_error
    st.error(f"**{err['title']}.** {err['advice']}")
    if st.session_state.workflow:
        render_workflow(st.session_state.workflow)
    with st.expander("Technical details"):
        st.code(err["details"])
    if st.session_state.last_job:
        st.button("Try again", key="btn_retry", on_click=cb_queue_job, args=(st.session_state.last_job,))


def render_configuration():
    tavily_ok = has_key("TAVILY_API_KEY")
    with st.container(key="config_panel"):
        st.markdown("#### Create a blog")
        st.text_area("Topic", key="topic_input", height=120,
                     placeholder="What should the article explain? Add the angle or question you care about.")
        st.caption("Quick start")
        cols = st.columns(len(EXAMPLE_TOPICS))
        for col, topic in zip(cols, EXAMPLE_TOPICS):
            col.button(topic, key=f"ex_{slugify(topic)}", on_click=cb_set_topic, args=(topic,))

        c1, c2, c3 = st.columns(3)
        c1.selectbox("Target audience", AUDIENCES, key="audience")
        c2.selectbox("Writing tone", TONES, key="tone")
        c3.toggle("Web research (Tavily)", key="use_research", disabled=not tavily_ok)
        if not tavily_ok:
            c3.caption("Add TAVILY_API_KEY to .env to enable research.")
        st.button("Generate blog", type="primary", key="btn_generate", on_click=cb_generate)


def render_recent_blogs():
    blogs = list_blogs()[:3]
    if not blogs:
        return
    st.markdown('<div class="section-title">Recent blogs</div>', unsafe_allow_html=True)
    cols = st.columns(3)
    for col, blog in zip(cols, blogs):
        with col:
            st.markdown(f'<div class="card"><div class="t">{esc(blog["title"])}</div>'
                        f'<div class="m">{format_time(blog["modified"])}</div></div>',
                        unsafe_allow_html=True)
            st.button("Open", key=f"recent_{blog['stem']}", on_click=cb_open_blog, args=(blog["stem"],))


def render_studio():
    if st.session_state.pending_job:
        render_generation_view()
        return
    st.markdown(
        f'<div class="hero"><h1>Welcome to {APP_NAME}</h1><p>Four AI agents plan, research, write and '
        'assemble your article. Enter a topic, pick an audience and tone, and watch each agent finish '
        'its part.</p></div>', unsafe_allow_html=True)
    saved = len(list_blogs())
    s1, s2, s3 = st.columns(3)
    s1.markdown(stat_card("Blogs saved", saved), unsafe_allow_html=True)
    s2.markdown(stat_card("Model", get_model_name()), unsafe_allow_html=True)
    s3.markdown(stat_card("Web research", "Ready" if has_key("TAVILY_API_KEY") else "Needs Tavily key"),
                unsafe_allow_html=True)
    st.write("")
    if st.session_state.last_error:
        render_error_panel()
        st.write("")
    render_configuration()
    render_recent_blogs()


# =============================================================================
# 10. GENERATED BLOG WORKSPACE
# =============================================================================
def copy_button(text):
    """Clipboard button with a fallback for browsers that block the Clipboard API in iframes."""
    payload = json.dumps(text).replace("</", "<\\/")
    page = f"""
    <button id="b" style="width:100%;height:40px;border-radius:12px;border:1px solid rgba(148,163,184,.3);
      background:#111829;color:#E6E9F2;font:600 14px system-ui,sans-serif;cursor:pointer">Copy blog</button>
    <script>
      const text = {payload};
      const b = document.getElementById('b');
      b.onclick = async () => {{
        try {{ await navigator.clipboard.writeText(text); }}
        catch (e) {{
          const t = document.createElement('textarea'); t.value = text;
          document.body.appendChild(t); t.select(); document.execCommand('copy'); t.remove();
        }}
        b.textContent = 'Copied ✓'; setTimeout(() => b.textContent = 'Copy blog', 1800);
      }};
    </script>"""
    try:
        components.html(page, height=46)
    except Exception:  # noqa: BLE001
        st.caption("Copy is unavailable in this Streamlit version. Use the Raw Markdown box below.")


def render_sources(blog):
    sources = blog.get("sources") or []
    if sources:
        st.markdown("Links listed by the Researcher agent in its source notes (taken from the Tavily results):")
        for src in sources:
            st.markdown(f"- [{src.get('title') or src['url']}]({src['url']})")
    elif blog.get("use_research"):
        st.info("Web research was on, but no source URLs were listed in the research notes.")
    else:
        st.info("Web research was off for this blog, so there are no references.")
    if blog.get("research_notes"):
        with st.expander("Research notes written by the Researcher agent"):
            st.markdown(blog["research_notes"])


def render_workspace():
    blog = st.session_state.current_blog
    if not blog:
        st.markdown('<div class="hero"><h1>No blog open</h1><p>Generate a new blog or open one from '
                    'History to read it here.</p></div>', unsafe_allow_html=True)
        st.button("Create a blog", key="ws_empty_cta", on_click=goto, args=("Studio",))
        return

    st.markdown(f'<h2 style="margin-bottom:.2rem">{esc(blog["title"])}</h2>', unsafe_allow_html=True)
    meta = [blog["audience"], blog["tone"],
            "Web research" if blog["use_research"] else "No web research",
            f"{word_count(blog['markdown']):,} words", blog["model"]]
    if blog.get("duration_s"):
        meta.append(f"{blog['duration_s']} s")
    st.markdown(chips(meta), unsafe_allow_html=True)

    slug = slugify(blog["title"])
    a, b, c, d, e = st.columns(5)
    with a:
        copy_button(blog["markdown"])
    b.download_button("Download .md", blog["markdown"], file_name=f"{slug}.md",
                      mime="text/markdown", key="dl_md")
    c.download_button("Download .txt", markdown_to_text(blog["markdown"]), file_name=f"{slug}.txt",
                      mime="text/plain", key="dl_txt")
    saved = bool(blog.get("saved_stem"))
    d.button("Saved ✓" if saved else "Save to folder", key="btn_save", disabled=saved, on_click=cb_save_current)
    e.button("Regenerate", key="btn_regen", on_click=cb_queue_job, args=({
        "topic": blog["topic"],
        "audience": blog["audience"] if blog["audience"] in AUDIENCES else "General readers",
        "tone": blog["tone"] if blog["tone"] in TONES else "Professional",
        "use_research": bool(blog["use_research"] and has_key("TAVILY_API_KEY")),
    },))

    tab_article, tab_sources, tab_workflow = st.tabs(["Article", "References", "Agent workflow"])
    with tab_article:
        with st.container(key="reader"):
            st.markdown(blog["markdown"])
        with st.expander("Raw Markdown (use the copy icon in the corner)"):
            st.code(blog["markdown"], language="markdown")
    with tab_sources:
        render_sources(blog)
    with tab_workflow:
        if blog.get("workflow"):
            render_workflow(blog["workflow"])
        else:
            st.info("Workflow details are only kept for blogs generated in the current session.")


# =============================================================================
# 11. BLOG HISTORY
# =============================================================================
def render_history():
    st.markdown('<div class="hero"><h1>Blog history</h1><p>Every blog saved in the generated_blogs '
                'folder. Open, download or delete them here.</p></div>', unsafe_allow_html=True)
    blogs = list_blogs()
    if not blogs:
        st.info("Nothing saved yet. Generate a blog and it will appear here.")
        st.button("Create a blog", key="hist_cta", on_click=goto, args=("Studio",))
        return
    query = st.text_input("Search by title", key="history_query", placeholder="Type to filter…")
    shown = [b for b in blogs if query.lower() in b["title"].lower()]
    st.caption(f"{len(shown)} of {len(blogs)} blogs")
    for blog in shown:
        stem = blog["stem"]
        with st.container(border=True):
            st.markdown(f'<div class="t" style="font-weight:700">{esc(blog["title"])}</div>'
                        f'<div class="card m" style="border:0;padding:0;background:none">'
                        f'{format_time(blog["modified"])}</div>', unsafe_allow_html=True)
            c1, c2, c3 = st.columns(3)
            c1.button("Open", key=f"open_{stem}", on_click=cb_open_blog, args=(stem,))
            try:
                data = (GENERATED_DIR / f"{stem}.md").read_text(encoding="utf-8")
                c2.download_button("Download .md", data, file_name=f"{stem}.md",
                                   mime="text/markdown", key=f"dl_{stem}")
            except OSError:
                c2.caption("File unavailable")
            c3.button("Delete", key=f"del_{stem}", on_click=cb_ask_delete, args=(stem,))
            if st.session_state.confirm_delete == stem:
                st.warning("Delete this blog permanently? This cannot be undone.")
                d1, d2 = st.columns(2)
                d1.button("Yes, delete", key=f"yes_{stem}", type="primary",
                          on_click=cb_confirm_delete, args=(stem,))
                d2.button("Cancel", key=f"no_{stem}", on_click=cb_cancel_delete)


# =============================================================================
# 12. SETTINGS
# =============================================================================
def test_connection(kind):
    """Make one tiny real call so the status is verified, not assumed."""
    try:
        if kind == "groq":
            get_llm().invoke("Reply with the single word: ok")
        else:
            search_web("connection test", max_results=1)
        return True, "Connection works."
    except Exception as exc:  # noqa: BLE001
        title, advice = friendly_error(exc)
        return False, f"{title}. {advice}"


def render_settings():
    st.markdown('<div class="hero"><h1>Settings</h1><p>Review your configuration. API keys are read '
                'from .env and are never shown here.</p></div>', unsafe_allow_html=True)
    left, right = st.columns(2)
    with left:
        with st.container(border=True):
            st.markdown("**Model**")
            st.write(f"Groq model: `{get_model_name()}`")
            st.caption("Change it by setting GROQ_MODEL in .env, then restart the app.")
            st.markdown("**Generation**")
            st.toggle("Save every finished blog automatically", key="auto_save")
            st.caption(f"Parallel writer calls are limited to {MAX_CONCURRENCY} to reduce rate-limit errors.")
    with right:
        with st.container(border=True):
            st.markdown("**API configuration**")
            st.markdown(pill("GROQ_API_KEY", has_key("GROQ_API_KEY"))
                        + pill("TAVILY_API_KEY", has_key("TAVILY_API_KEY")), unsafe_allow_html=True)
            st.markdown(pill("Tavily research", has_key("TAVILY_API_KEY"), "Available", "Unavailable"),
                        unsafe_allow_html=True)
            t1, t2 = st.columns(2)
            if t1.button("Test Groq", key="test_groq", disabled=not has_key("GROQ_API_KEY")):
                with st.spinner("Contacting Groq…"):
                    ok, msg = test_connection("groq")
                (st.success if ok else st.error)(msg)
            if t2.button("Test Tavily", key="test_tavily", disabled=not has_key("TAVILY_API_KEY")):
                with st.spinner("Contacting Tavily…"):
                    ok, msg = test_connection("tavily")
                (st.success if ok else st.error)(msg)
    with st.container(border=True):
        st.markdown("**Application information**")
        st.write(f"{APP_NAME} · Streamlit {pkg_version('streamlit')} · LangGraph {pkg_version('langgraph')} · "
                 f"LangChain Groq {pkg_version('langchain-groq')}")
        st.write(f"Saved blogs folder: `{GENERATED_DIR}`")


# =============================================================================
# 13. MAIN APPLICATION ENTRY POINT
# =============================================================================
def main():
    init_session_state()
    inject_css()
    busy = bool(st.session_state.pending_job)
    render_sidebar(busy)
    show_flash()

    page = st.session_state.nav_page
    if page == "Studio":
        render_studio()
    elif page == "Workspace":
        render_workspace()
    elif page == "History":
        render_history()
    else:
        render_settings()


main()
