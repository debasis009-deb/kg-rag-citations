"""
setup_check.py — verify environment readiness for KG-RAG project.

5-point check (gstack completeness fix: not just "services up" but full readiness):
  1. Python deps installed (streamlit, ollama, neo4j, dotenv, fitz)
  2. Ollama service reachable at OLLAMA_HOST
  3. OLLAMA_MODEL pulled locally (ollama.list())
  4. Neo4j reachable on NEO4J_URI (Bolt handshake)
  5. .env present

Usage:  python scripts/setup_check.py
Exit code 0 = all green; 1 = something missing (prints exactly what).
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from dotenv import load_dotenv  # noqa: E402

load_dotenv()

CHECKS = []


def check(name):
    def deco(fn):
        CHECKS.append((name, fn))
        return fn
    return deco


@check("1. Python dependencies")
def check_deps():
    missing = []
    for mod in ("streamlit", "ollama", "neo4j", "dotenv", "fitz"):
        try:
            __import__(mod)
        except ImportError:
            missing.append(mod)
    if missing:
        return False, f"missing: {', '.join(missing)}  ->  pip install -r requirements.txt"
    return True, "all installed"


@check("2. Ollama service")
def check_ollama_up():
    try:
        import ollama
        host = os.getenv("OLLAMA_HOST", "http://localhost:11434")
        client = ollama.Client(host=host)
        client.list()
        return True, f"reachable at {host}"
    except Exception as e:
        return False, f"not reachable ({e.__class__.__name__})  ->  start Ollama app or run 'ollama serve'"


@check("3. Ollama model pulled")
def check_model():
    try:
        import ollama
        host = os.getenv("OLLAMA_HOST", "http://localhost:11434")
        model = os.getenv("OLLAMA_MODEL", "llama3.2")
        names = [m.model for m in ollama.Client(host=host).list().models]
        if any(model in n for n in names):
            return True, f"{model} available"
        return False, f"{model} not found (have: {names or 'none'})  ->  ollama pull {model}"
    except Exception:
        return False, "skipped (service down)"


@check("4. Neo4j Bolt")
def check_neo4j():
    uri = os.getenv("NEO4J_URI", "bolt://localhost:7687")
    user = os.getenv("NEO4J_USER", "neo4j")
    pwd = os.getenv("NEO4J_PASSWORD", "password")
    try:
        from neo4j import GraphDatabase
        driver = GraphDatabase.driver(uri, auth=(user, pwd))
        driver.verify_connectivity()
        driver.close()
        return True, f"connected {uri}"
    except Exception as e:
        msg = str(e).splitlines()[0][:80] if str(e) else e.__class__.__name__
        return False, f"cannot connect {uri} ({msg})"


@check("5. .env file")
def check_env():
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    if os.path.exists(os.path.join(root, ".env")):
        return True, "present"
    return False, "missing  ->  copy .env.example to .env"


def main():
    print("=" * 60)
    print("KG-RAG setup check")
    print("=" * 60)
    all_ok = True
    results = []
    for name, fn in CHECKS:
        try:
            ok, detail = fn()
        except Exception as e:
            ok, detail = False, f"check crashed: {e}"
        all_ok &= ok
        mark = "PASS" if ok else "FAIL"
        print(f"[{mark}] {name}: {detail}")
        results.append(ok)

    print("=" * 60)
    if all_ok:
        print("ALL GREEN - ready to build the graph.")
    else:
        print(f"{results.count(False)} item(s) need attention (listed above).")
    sys.exit(0 if all_ok else 1)


if __name__ == "__main__":
    main()
