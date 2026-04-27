"""
eval/llm_factory.py
===================

Provider-agnostic factory for the eval/ harness. Reads provider choice
from .env and returns:

  - a chat LLM (LangChain BaseChatModel)
  - an embeddings model (LangChain Embeddings)
  - the same two wrapped for Ragas (LangchainLLMWrapper / LangchainEmbeddingsWrapper)

Default configuration (matches the Path A choice — fully OpenAI-free):

  LLM_PROVIDER         = groq
  GROQ_API_KEY         = gsk_...
  GROQ_MODEL           = llama-3.3-70b-versatile

  EMBEDDINGS_PROVIDER  = huggingface
  HF_EMBEDDING_MODEL   = sentence-transformers/all-MiniLM-L6-v2

To use OpenAI instead, set LLM_PROVIDER=openai or
EMBEDDINGS_PROVIDER=openai and supply OPENAI_API_KEY (and optionally
OPENAI_CHAT_MODEL / OPENAI_EMBEDDING_MODEL). When using Groq, the
factory deliberately does NOT read OPENAI_API_KEY or OPENAI_BASE_URL —
that prevents the wrong-provider routing trap.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

# Trigger .env load via existing config module.
from config import OPENAI_API_KEY  # noqa: F401, E402  (side-effect: load_dotenv)

DEFAULT_GROQ_MODEL = "llama-3.3-70b-versatile"
DEFAULT_OPENAI_CHAT_MODEL = "gpt-4o-mini"
DEFAULT_HF_EMBEDDING_MODEL = "sentence-transformers/all-MiniLM-L6-v2"
DEFAULT_OPENAI_EMBEDDING_MODEL = "text-embedding-3-small"

DEFAULT_DO_BASE_URL = "https://inference.do-ai.run/v1"
DEFAULT_DO_CHAT_MODEL = "llama3.3-70b-instruct"
DEFAULT_DO_EMBEDDING_MODEL = "gte-large-en-v1.5"


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def _provider() -> str:
    return (os.environ.get("LLM_PROVIDER") or "groq").strip().lower()


def _emb_provider() -> str:
    return (os.environ.get("EMBEDDINGS_PROVIDER") or "huggingface").strip().lower()


def _strip_openai_env_for_groq() -> None:
    """
    When using Groq, ensure stray OPENAI_BASE_URL doesn't poison any
    code path that still constructs an OpenAI client (e.g. the official
    `openai` SDK auto-reads OPENAI_BASE_URL even for non-LangChain code).

    We *only* unset within this process; .env on disk is untouched.
    """
    if "OPENAI_BASE_URL" in os.environ:
        # Don't actually delete it (user may want it later); just shadow.
        os.environ["_ORIGINAL_OPENAI_BASE_URL"] = os.environ.pop("OPENAI_BASE_URL")


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------
def describe() -> dict:
    """Return a dict describing the active provider configuration."""
    prov = _provider()
    eprov = _emb_provider()
    info = {
        "llm_provider": prov,
        "embeddings_provider": eprov,
    }
    if prov == "groq":
        info["chat_model"] = os.environ.get("GROQ_MODEL", DEFAULT_GROQ_MODEL)
    elif prov == "digitalocean":
        info["chat_model"] = os.environ.get("DO_CHAT_MODEL", DEFAULT_DO_CHAT_MODEL)
    else:
        info["chat_model"] = os.environ.get("OPENAI_CHAT_MODEL", DEFAULT_OPENAI_CHAT_MODEL)

    if eprov == "huggingface":
        info["embedding_model"] = os.environ.get("HF_EMBEDDING_MODEL", DEFAULT_HF_EMBEDDING_MODEL)
    elif eprov == "digitalocean":
        info["embedding_model"] = os.environ.get("DO_EMBEDDING_MODEL", DEFAULT_DO_EMBEDDING_MODEL)
    else:
        info["embedding_model"] = os.environ.get(
            "OPENAI_EMBEDDING_MODEL", DEFAULT_OPENAI_EMBEDDING_MODEL
        )
    return info


def build_chat_llm():
    """Return a LangChain BaseChatModel based on LLM_PROVIDER."""
    prov = _provider()
    if prov == "groq":
        _strip_openai_env_for_groq()
        try:
            from langchain_groq import ChatGroq
        except ImportError as e:
            raise ImportError(
                "langchain-groq not installed. `pip install langchain-groq`."
            ) from e
        api_key = os.environ.get("GROQ_API_KEY") or ""
        if not api_key:
            raise RuntimeError("GROQ_API_KEY is missing in .env.")
        model = os.environ.get("GROQ_MODEL", DEFAULT_GROQ_MODEL)
        return ChatGroq(model=model, temperature=0, api_key=api_key)

    if prov == "openai":
        try:
            from langchain_openai import ChatOpenAI
        except ImportError as e:
            raise ImportError("langchain-openai not installed.") from e
        api_key = os.environ.get("OPENAI_API_KEY") or ""
        if not api_key or api_key.startswith("gsk_"):
            raise RuntimeError(
                "LLM_PROVIDER=openai but OPENAI_API_KEY is missing or looks like a Groq key (gsk_...)."
            )
        model = os.environ.get("OPENAI_CHAT_MODEL", DEFAULT_OPENAI_CHAT_MODEL)
        return ChatOpenAI(model=model, temperature=0, api_key=api_key)

    if prov == "digitalocean":
        # DigitalOcean's GenAI inference endpoint is OpenAI-compatible. We
        # use ChatOpenAI with a custom base_url so we don't need a separate
        # SDK. Strip any stale OPENAI_BASE_URL env so it can't override.
        try:
            from langchain_openai import ChatOpenAI
        except ImportError as e:
            raise ImportError("langchain-openai not installed.") from e
        api_key = os.environ.get("DO_API_KEY") or ""
        if not api_key:
            raise RuntimeError("LLM_PROVIDER=digitalocean but DO_API_KEY is missing in .env.")
        base = os.environ.get("DO_BASE_URL") or DEFAULT_DO_BASE_URL
        model = os.environ.get("DO_CHAT_MODEL", DEFAULT_DO_CHAT_MODEL)
        if "OPENAI_BASE_URL" in os.environ:
            os.environ["_ORIGINAL_OPENAI_BASE_URL"] = os.environ.pop("OPENAI_BASE_URL")
        return ChatOpenAI(model=model, temperature=0, api_key=api_key, base_url=base)

    raise ValueError(
        f"Unknown LLM_PROVIDER={prov!r} (expected 'groq', 'openai', or 'digitalocean')."
    )


def build_embeddings():
    """Return a LangChain Embeddings instance based on EMBEDDINGS_PROVIDER."""
    eprov = _emb_provider()
    if eprov == "huggingface":
        try:
            from langchain_huggingface import HuggingFaceEmbeddings
        except ImportError as e:
            raise ImportError(
                "langchain-huggingface not installed. "
                "`pip install langchain-huggingface sentence-transformers`."
            ) from e
        model = os.environ.get("HF_EMBEDDING_MODEL", DEFAULT_HF_EMBEDDING_MODEL)
        # CPU is fine for our tiny corpus; first run downloads the model (~80MB).
        return HuggingFaceEmbeddings(
            model_name=model,
            model_kwargs={"device": "cpu"},
            encode_kwargs={"normalize_embeddings": True},
        )

    if eprov == "openai":
        try:
            from langchain_openai import OpenAIEmbeddings
        except ImportError as e:
            raise ImportError("langchain-openai not installed.") from e
        api_key = os.environ.get("OPENAI_API_KEY") or ""
        if not api_key or api_key.startswith("gsk_"):
            raise RuntimeError(
                "EMBEDDINGS_PROVIDER=openai but OPENAI_API_KEY is missing or looks like a Groq key."
            )
        model = os.environ.get("OPENAI_EMBEDDING_MODEL", DEFAULT_OPENAI_EMBEDDING_MODEL)
        return OpenAIEmbeddings(model=model, api_key=api_key)

    if eprov == "digitalocean":
        try:
            from langchain_openai import OpenAIEmbeddings
        except ImportError as e:
            raise ImportError("langchain-openai not installed.") from e
        api_key = os.environ.get("DO_API_KEY") or ""
        if not api_key:
            raise RuntimeError("EMBEDDINGS_PROVIDER=digitalocean but DO_API_KEY is missing.")
        base = os.environ.get("DO_BASE_URL") or DEFAULT_DO_BASE_URL
        model = os.environ.get("DO_EMBEDDING_MODEL", DEFAULT_DO_EMBEDDING_MODEL)
        # langchain_openai sends a `dimensions` field by default, which DO's
        # OpenAI-compatible endpoint may reject; set check_embedding_ctx_length
        # off so we don't compute pre-flight tokenizers for the DO model.
        return OpenAIEmbeddings(
            model=model,
            api_key=api_key,
            base_url=base,
            check_embedding_ctx_length=False,
        )

    raise ValueError(
        f"Unknown EMBEDDINGS_PROVIDER={eprov!r} "
        "(expected 'huggingface', 'openai', or 'digitalocean')."
    )


def build_for_ragas():
    """Build the Ragas-wrapped (judge_llm, judge_embeddings) pair."""
    from ragas.llms import LangchainLLMWrapper
    from ragas.embeddings import LangchainEmbeddingsWrapper

    chat = build_chat_llm()
    emb = build_embeddings()
    return LangchainLLMWrapper(chat), LangchainEmbeddingsWrapper(emb)


def print_active_config() -> None:
    info = describe()
    print(
        f"[llm_factory] chat={info['llm_provider']}:{info['chat_model']}  "
        f"embeddings={info['embeddings_provider']}:{info['embedding_model']}"
    )


if __name__ == "__main__":
    print_active_config()
