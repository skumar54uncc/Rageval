from __future__ import annotations

import math
from typing import Tuple

import tiktoken

from config import TIKTOKEN_ENCODING
from eval.cost_calculator import calculate_cost


def count_tokens(text: str, encoding_name: str | None = None) -> int:
    enc = encoding_name or TIKTOKEN_ENCODING
    try:
        tokenizer = tiktoken.get_encoding(enc)
    except Exception:
        tokenizer = tiktoken.get_encoding("cl100k_base")
    return len(tokenizer.encode(text))


def estimate_cost(model: str, input_tokens: int, output_tokens: int) -> float:
    """Wrapper for canonical calculate_cost.

    Keeps previous rounding behavior (micro-dollar ceiling) while delegating
    pricing to `eval.cost_calculator.calculate_cost` which holds canonical prices.
    """
    cost = calculate_cost(model, int(input_tokens), int(output_tokens))
    # preserve old rounding/ceiling behavior to micro-dollars for consistency
    return float(math.ceil(cost * 1e6) / 1e6)


def format_usd(x: float) -> str:
    return f"${x:.6f}"


def tokens_from_prompt_and_response(prompt: str, response: str) -> Tuple[int, int]:
    in_toks = count_tokens(prompt)
    out_toks = count_tokens(response)
    return in_toks, out_toks
