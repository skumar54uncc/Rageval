"""
eval/_preflight.py
==================

Pre-flight diagnostic: verifies (1) required Python packages are installed,
(2) .env values are loaded, (3) Neo4j is reachable.

Does NOT call any LLM or embedding provider — safe to run with any API key.

Run from repo root:
    python eval/_preflight.py
"""

from __future__ import annotations

import importlib
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

REQUIRED_MODULES = [
    "neo4j",
    "neo4j_graphrag",
    "rdflib",
    "dotenv",
    "loguru",
    "pandas",
    "ragas",
    "langchain_openai",
    "langchain_groq",
    "langchain_huggingface",
    "langchain_community",
    "langchain_text_splitters",
    "sentence_transformers",
    "chromadb",
    "matplotlib",
]


def check_modules() -> list[str]:
    print("[preflight] Python modules:")
    missing: list[str] = []
    for m in REQUIRED_MODULES:
        try:
            mod = importlib.import_module(m)
            ver = getattr(mod, "__version__", "?")
            print(f"   OK   {m:<30} {ver}")
        except Exception as e:
            print(f"   MISS {m:<30} ({type(e).__name__}: {e})")
            missing.append(m)
    return missing


def check_env() -> dict[str, str]:
    print("\n[preflight] Environment:")
    from config import (
        OPENAI_API_KEY,
        NEO4J_URI,
        NEO4J_USERNAME,
        NEO4J_PASSWORD,
    )

    def _redact(v: str) -> str:
        if not v:
            return "<missing>"
        if len(v) <= 8:
            return v[:2] + "***"
        return v[:4] + "..." + v[-2:] + f" (len {len(v)})"

    state = {
        "OPENAI_API_KEY": OPENAI_API_KEY,
        "NEO4J_URI": NEO4J_URI,
        "NEO4J_USERNAME": NEO4J_USERNAME,
        "NEO4J_PASSWORD": NEO4J_PASSWORD,
    }
    for k, v in state.items():
        print(f"   {k:<20} {_redact(v) if 'KEY' in k or 'PASS' in k else (v or '<missing>')}")
    return state


def check_neo4j() -> bool:
    print("\n[preflight] Neo4j:")
    try:
        from graph import Neo4jClient
    except Exception as e:
        print(f"   FAIL  could not import Neo4jClient: {e}")
        return False
    try:
        client = Neo4jClient()
        driver = client()
        with driver.session() as s:
            rec = s.run("RETURN 1 AS x").single()
            assert rec and rec["x"] == 1
        client.close()
        print("   OK    connected, ran `RETURN 1`.")
        return True
    except Exception as e:
        print(f"   FAIL  {type(e).__name__}: {e}")
        print("         -> Start Neo4j Desktop and verify NEO4J_URI / USER / PASS in .env.")
        return False


def check_provider_config() -> None:
    """Validate the eval/ provider config (LLM_PROVIDER, EMBEDDINGS_PROVIDER)."""
    import os

    print("\n[preflight] eval/ provider config:")
    try:
        from eval.llm_factory import describe  # noqa: WPS433
    except Exception as e:
        print(f"   FAIL  could not import llm_factory: {e}")
        return

    cfg = describe()
    print(f"   chat        : {cfg['llm_provider']}:{cfg['chat_model']}")
    print(f"   embeddings  : {cfg['embeddings_provider']}:{cfg['embedding_model']}")

    issues: list[str] = []

    if cfg["llm_provider"] == "groq":
        if not os.environ.get("GROQ_API_KEY"):
            issues.append("GROQ_API_KEY is not set (LLM_PROVIDER=groq).")
    elif cfg["llm_provider"] == "openai":
        k = os.environ.get("OPENAI_API_KEY", "")
        if not k or k.startswith("gsk_"):
            issues.append("LLM_PROVIDER=openai but OPENAI_API_KEY is missing or a Groq key.")

    if cfg["embeddings_provider"] == "openai":
        k = os.environ.get("OPENAI_API_KEY", "")
        if not k or k.startswith("gsk_"):
            issues.append(
                "EMBEDDINGS_PROVIDER=openai but OPENAI_API_KEY is missing or a Groq key."
            )

    # Heads-up if both are set in a way that suggests stale config.
    if "OPENAI_BASE_URL" in os.environ and cfg["llm_provider"] != "openai":
        print(
            "   note  OPENAI_BASE_URL is set; it will be ignored at runtime "
            "(provider=Groq routes via langchain-groq directly)."
        )

    if issues:
        for msg in issues:
            print(f"   FAIL  {msg}")
    else:
        print("   OK    provider configuration looks consistent.")


def main() -> int:
    print("=" * 72)
    print(" Pre-flight diagnostic (no LLM calls made)")
    print("=" * 72)
    missing = check_modules()
    check_env()
    neo4j_ok = check_neo4j()
    check_provider_config()

    print()
    print("=" * 72)
    if missing:
        print(f" MISSING PACKAGES: {missing}")
        print(f"   pip install -r requirements.txt")
    if not neo4j_ok:
        print(" NEO4J: not reachable. Start Neo4j Desktop before running Week 2 step 2.")
    print("=" * 72)
    return 0 if (not missing and neo4j_ok) else 1


if __name__ == "__main__":
    sys.exit(main())
