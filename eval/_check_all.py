"""
End-to-end .env sanity check.

Verifies (without spending more than a few cents in tokens):
  1. Aura connects + auths.
  2. DigitalOcean chat works.
  3. DigitalOcean embeddings work.
  4. OpenAI chat (gpt-4o-mini) works.
  5. OpenAI embeddings (text-embedding-3-large, the model graph.py needs) works.
"""
from __future__ import annotations

import os
import sys
import time
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from config import (  # noqa: E402  (also loads .env via dotenv)
    NEO4J_URI,
    NEO4J_USERNAME,
    NEO4J_PASSWORD,
    OPENAI_API_KEY,
)


def section(name: str) -> None:
    print()
    print("=" * 72)
    print(f" {name}")
    print("=" * 72)


def check_aura() -> bool:
    section("[1] Aura — connection + auth")
    print(f"   uri  = {NEO4J_URI}")
    print(f"   user = {NEO4J_USERNAME}")
    print(f"   pass = {NEO4J_PASSWORD[:4]}...{NEO4J_PASSWORD[-2:]} (len {len(NEO4J_PASSWORD)})")
    try:
        from neo4j import GraphDatabase
        driver = GraphDatabase.driver(NEO4J_URI, auth=(NEO4J_USERNAME, NEO4J_PASSWORD))
        with driver.session() as s:
            rec = s.run("RETURN 1 AS x, 'pong' AS y").single()
            cnt = s.run("MATCH (n) RETURN count(n) AS c").single()
        driver.close()
        print(f"   OK   reachable, RETURN -> x={rec['x']}, y={rec['y']!r}")
        print(f"        node count in DB: {cnt['c']}  ({'empty — KG not yet built' if cnt['c'] == 0 else 'has data'})")
        return True
    except Exception as e:
        print(f"   FAIL {type(e).__name__}: {e}")
        return False


def check_digitalocean() -> bool:
    section("[2/3] DigitalOcean GenAI — chat + embeddings")
    base = os.environ.get("DO_BASE_URL", "")
    key = os.environ.get("DO_API_KEY", "")
    chat_model = os.environ.get("DO_CHAT_MODEL", "llama3.3-70b-instruct")
    emb_model = os.environ.get("DO_EMBEDDING_MODEL", "gte-large-en-v1.5")
    print(f"   base = {base}")
    print(f"   key  = {key[:8]}...{key[-4:]} (len {len(key)})")

    ok_chat = False
    ok_emb = False
    try:
        from openai import OpenAI
        client = OpenAI(api_key=key, base_url=base)

        t0 = time.time()
        resp = client.chat.completions.create(
            model=chat_model,
            messages=[{"role": "user", "content": "Reply with the single word: ok"}],
            max_tokens=4,
            temperature=0,
        )
        ans = (resp.choices[0].message.content or "").strip()
        print(f"   OK   chat ({chat_model}) {time.time()-t0:.2f}s  reply={ans!r}")
        ok_chat = True
    except Exception as e:
        print(f"   FAIL chat ({chat_model}): {type(e).__name__}: {e}")

    try:
        from openai import OpenAI
        client = OpenAI(api_key=key, base_url=base)
        t0 = time.time()
        emb = client.embeddings.create(model=emb_model, input="Hello Honeywell")
        v = emb.data[0].embedding
        print(f"   OK   embeddings ({emb_model}) {time.time()-t0:.2f}s  dim={len(v)}")
        ok_emb = True
    except Exception as e:
        print(f"   FAIL embeddings ({emb_model}): {type(e).__name__}: {e}")

    return ok_chat and ok_emb


def check_openai() -> bool:
    section("[4/5] OpenAI — chat (gpt-4o-mini) + embeddings (text-embedding-3-large)")
    if not OPENAI_API_KEY:
        print("   FAIL OPENAI_API_KEY missing in .env")
        return False
    if OPENAI_API_KEY.startswith("gsk_"):
        print("   FAIL OPENAI_API_KEY is a Groq key, not an OpenAI key.")
        return False
    print(f"   key  = {OPENAI_API_KEY[:8]}...{OPENAI_API_KEY[-4:]} (len {len(OPENAI_API_KEY)})")

    # Use a clean OpenAI client (NOT the DO base url).
    from openai import OpenAI
    client = OpenAI(api_key=OPENAI_API_KEY, base_url="https://api.openai.com/v1")

    ok_chat = False
    ok_emb = False
    try:
        t0 = time.time()
        resp = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[{"role": "user", "content": "Reply with the single word: ok"}],
            max_tokens=4,
            temperature=0,
        )
        ans = (resp.choices[0].message.content or "").strip()
        print(f"   OK   chat (gpt-4o-mini) {time.time()-t0:.2f}s  reply={ans!r}")
        ok_chat = True
    except Exception as e:
        print(f"   FAIL chat (gpt-4o-mini): {type(e).__name__}: {e}")

    # text-embedding-3-large is what graph.py / the existing Neo4j vector index uses.
    try:
        t0 = time.time()
        emb = client.embeddings.create(model="text-embedding-3-large", input="Hello Honeywell")
        v = emb.data[0].embedding
        print(f"   OK   embeddings (text-embedding-3-large) {time.time()-t0:.2f}s  dim={len(v)}")
        ok_emb = True
    except Exception as e:
        print(f"   FAIL embeddings (text-embedding-3-large): {type(e).__name__}: {e}")

    return ok_chat and ok_emb


def main() -> int:
    print(".env sanity check (small token spend, ~0.001 USD on OpenAI side)")
    a = check_aura()
    d = check_digitalocean()
    o = check_openai()
    print()
    print("=" * 72)
    print(f" Aura      : {'OK' if a else 'FAIL'}")
    print(f" DO chat+emb: {'OK' if d else 'FAIL'}")
    print(f" OpenAI    : {'OK' if o else 'FAIL'}")
    print("=" * 72)
    if a and d and o:
        print(" All three providers verified. You can run the full pipeline now.")
        return 0
    print(" One or more providers failing. See errors above.")
    return 1


if __name__ == "__main__":
    sys.exit(main())
