"""eval/cost_calculator.py
Canonical pricing constants (USD per 1,000,000 tokens) and helpers.

Pricing verified 2026-05-02 — update `verified_pricing_date` in outputs
if you refresh pricing in future.
"""
from __future__ import annotations

from typing import Dict, Any
import warnings

# PRICING_PER_MILLION: USD per 1_000_000 tokens
# Verified against https://openai.com/api/pricing/ on 2026-05-02
PRICING_PER_MILLION: Dict[str, Dict[str, float]] = {
    "gpt-4o-mini": {"prompt": 0.15, "completion": 0.60},
    "gpt-4o": {"prompt": 2.50, "completion": 10.00},
    "text-embedding-3-small": {"prompt": 0.02, "completion": 0.0},
    "text-embedding-3-large": {"prompt": 0.13, "completion": 0.0},
}

# Sanity ceiling (USD per single query) for 'mini' style models
SANITY_CEILING_USD_PER_QUERY = 0.50


def calculate_cost(model: str, prompt_tokens: int, completion_tokens: int) -> float:
    """Return estimated USD cost for the given model and token counts.

    Pricing values are expressed in USD per 1_000_000 tokens (per-million).
    """
    m = (model or "").lower()
    if m not in PRICING_PER_MILLION:
        # Unknown model: return 0.0 to avoid accidental large estimates
        return 0.0

    p = PRICING_PER_MILLION[m]
    cost = (prompt_tokens * p["prompt"] / 1_000_000) + (completion_tokens * p["completion"] / 1_000_000)

    # Make the warning loud and unlikely to be filtered in unattended runs
    if cost > SANITY_CEILING_USD_PER_QUERY and "mini" in m:
        warnings.simplefilter("default", UserWarning)
        warnings.warn(
            f"[COST SANITY] ${cost:.4f} for {model} exceeds ceiling ${SANITY_CEILING_USD_PER_QUERY}. "
            f"Tokens: prompt={prompt_tokens}, completion={completion_tokens}. Verify pricing constants and prompt size.",
            category=UserWarning,
            stacklevel=2,
        )

    return float(round(cost, 6))


def embedding_cost(embedding_model: str, embedding_tokens: int) -> float:
    info: Dict[str, Any] = PRICING_PER_MILLION.get(embedding_model, {})
    p = float(info.get("prompt", 0.0)) if info else 0.0
    cost = (embedding_tokens * p) / 1_000_000
    return float(round(cost, 6))
