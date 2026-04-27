"""
eval/visualize_results.py
=========================

Generates 3 PNGs in `eval_outputs/figures/`:

  - fig_metrics_by_class.png:    grouped bar chart of mean metric scores
                                 by AutoQ class, faceted GraphRAG vs Baseline.
  - fig_winrate_heatmap.png:     heatmap of GraphRAG win rate (rows=class,
                                 cols=metric) on a red->white->green scale
                                 centered at 0.5.
  - fig_latency_comparison.png:  box plot of latency_seconds for GraphRAG
                                 vs Baseline, faceted by AutoQ class.

Uses matplotlib only (no seaborn). dpi=150, tight_layout.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")  # headless
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.colors import TwoSlopeNorm

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from eval import EVAL_OUTPUTS_DIR  # noqa: E402

FIG_DIR = EVAL_OUTPUTS_DIR / "figures"
FIG_DIR.mkdir(parents=True, exist_ok=True)

GRAPHRAG_BY_CLASS = EVAL_OUTPUTS_DIR / "graphrag_ragas_by_class.csv"
BASELINE_BY_CLASS = EVAL_OUTPUTS_DIR / "baseline_ragas_by_class.csv"
WIN_RATE_BY_CLASS = EVAL_OUTPUTS_DIR / "win_rate_by_class.csv"
GRAPHRAG_RESULTS = REPO_ROOT / "graphrag_autoq_results.json"
BASELINE_RESULTS = EVAL_OUTPUTS_DIR / "baseline_rag_results.json"

METRICS = [
    "faithfulness",
    "answer_relevancy",
    "llm_context_precision_with_reference",
    "context_entity_recall",
]
METRIC_SHORT = {
    "faithfulness": "Faith",
    "answer_relevancy": "AnsRel",
    "llm_context_precision_with_reference": "CtxPrec",
    "context_entity_recall": "EntRecall",
}


def _load_optional(path: Path) -> pd.DataFrame | None:
    if not path.exists():
        return None
    try:
        return pd.read_csv(path)
    except Exception as e:
        print(f"[visualize] WARN: could not load {path}: {e}")
        return None


# ---------------------------------------------------------------------------
# Figure 1: grouped bar — metrics by class, GraphRAG vs Baseline
# ---------------------------------------------------------------------------
def plot_metrics_by_class() -> Path | None:
    g = _load_optional(GRAPHRAG_BY_CLASS)
    b = _load_optional(BASELINE_BY_CLASS)
    if g is None or b is None:
        print("[visualize] Skipping fig_metrics_by_class.png (missing inputs)")
        return None

    classes = sorted(set(g["class"].dropna().tolist()) | set(b["class"].dropna().tolist()))
    metrics = [m for m in METRICS if m in g.columns and m in b.columns]
    if not metrics:
        print("[visualize] No shared metric columns; skipping fig_metrics_by_class.png")
        return None

    fig, axes = plt.subplots(1, 2, figsize=(14, 5.5), sharey=True)

    x = np.arange(len(classes))
    width = 0.8 / len(metrics)
    colors = plt.get_cmap("tab10").colors

    for ax, df, title in (
        (axes[0], g, "GraphRAG"),
        (axes[1], b, "Baseline"),
    ):
        for i, m in enumerate(metrics):
            heights = []
            for c in classes:
                row = df[df["class"] == c]
                heights.append(float(row[m].iloc[0]) if not row.empty and m in row.columns else np.nan)
            offset = (i - (len(metrics) - 1) / 2) * width
            ax.bar(
                x + offset,
                heights,
                width,
                label=METRIC_SHORT.get(m, m),
                color=colors[i % len(colors)],
            )
        ax.set_xticks(x)
        ax.set_xticklabels(classes, rotation=20, ha="right")
        ax.set_ylim(0, 1.05)
        ax.set_title(title)
        ax.set_ylabel("mean score")
        ax.grid(axis="y", linestyle=":", alpha=0.5)

    axes[0].legend(loc="upper right", fontsize=9)
    fig.suptitle("Ragas mean metric scores by AutoQ class", fontsize=13)
    fig.tight_layout()
    out = FIG_DIR / "fig_metrics_by_class.png"
    fig.savefig(out, dpi=150)
    plt.close(fig)
    print(f"[visualize] Saved {out}")
    return out


# ---------------------------------------------------------------------------
# Figure 2: heatmap — GraphRAG win rate (class x metric)
# ---------------------------------------------------------------------------
def plot_winrate_heatmap() -> Path | None:
    df = _load_optional(WIN_RATE_BY_CLASS)
    if df is None:
        print("[visualize] Skipping fig_winrate_heatmap.png (no win_rate_by_class.csv)")
        return None
    metrics = [m for m in METRICS if m in df.columns]
    if not metrics:
        print("[visualize] No metric columns in win_rate_by_class.csv")
        return None

    df = df.sort_values("class").reset_index(drop=True)
    classes = df["class"].astype(str).tolist()
    matrix = df[metrics].to_numpy(dtype=float)

    fig, ax = plt.subplots(figsize=(8.5, max(3.0, 0.7 * len(classes) + 1.2)))

    norm = TwoSlopeNorm(vmin=0.0, vcenter=0.5, vmax=1.0)
    cmap = plt.get_cmap("RdYlGn")
    im = ax.imshow(matrix, aspect="auto", norm=norm, cmap=cmap)

    ax.set_xticks(np.arange(len(metrics)))
    ax.set_xticklabels([METRIC_SHORT.get(m, m) for m in metrics], rotation=20, ha="right")
    ax.set_yticks(np.arange(len(classes)))
    ax.set_yticklabels(classes)

    for i in range(len(classes)):
        for j in range(len(metrics)):
            v = matrix[i, j]
            txt = "n/a" if np.isnan(v) else f"{v:.2f}"
            ax.text(j, i, txt, ha="center", va="center", fontsize=10, color="black")

    cbar = fig.colorbar(im, ax=ax)
    cbar.set_label("GraphRAG win rate (centered at 0.5)")

    ax.set_title("GraphRAG win rate, by AutoQ class x metric")
    fig.tight_layout()
    out = FIG_DIR / "fig_winrate_heatmap.png"
    fig.savefig(out, dpi=150)
    plt.close(fig)
    print(f"[visualize] Saved {out}")
    return out


# ---------------------------------------------------------------------------
# Figure 3: latency box plot — GraphRAG vs Baseline, faceted by class
# ---------------------------------------------------------------------------
def plot_latency_comparison() -> Path | None:
    if not GRAPHRAG_RESULTS.exists():
        print("[visualize] Skipping fig_latency_comparison.png (no graphrag results)")
        return None
    if not BASELINE_RESULTS.exists():
        print("[visualize] Skipping fig_latency_comparison.png (no baseline results)")
        return None

    g_raw = json.loads(GRAPHRAG_RESULTS.read_text(encoding="utf-8"))
    b_raw = json.loads(BASELINE_RESULTS.read_text(encoding="utf-8"))

    g_df = pd.DataFrame(g_raw)[["id", "class", "latency_seconds"]].assign(system="GraphRAG")
    b_df = pd.DataFrame(b_raw)[["id", "class", "latency_seconds"]].assign(system="Baseline")
    df = pd.concat([g_df, b_df], ignore_index=True)
    df = df.dropna(subset=["latency_seconds"])

    classes = sorted(df["class"].dropna().unique().tolist())

    n = len(classes)
    if n == 0:
        print("[visualize] No latency data to plot.")
        return None

    cols = min(2, n)
    rows = int(np.ceil(n / cols))
    fig, axes = plt.subplots(rows, cols, figsize=(6 * cols, 3.6 * rows), sharey=True)
    if rows * cols == 1:
        axes = np.array([[axes]])
    elif rows == 1:
        axes = np.array([axes])
    elif cols == 1:
        axes = np.array([[a] for a in axes])

    systems = ["GraphRAG", "Baseline"]
    colors = {"GraphRAG": "#3E7CB1", "Baseline": "#D8973C"}

    for idx, cls in enumerate(classes):
        r, c = divmod(idx, cols)
        ax = axes[r][c]
        data = [df[(df["class"] == cls) & (df["system"] == s)]["latency_seconds"].values for s in systems]
        bp = ax.boxplot(data, labels=systems, patch_artist=True, widths=0.5)
        for patch, sys_name in zip(bp["boxes"], systems):
            patch.set_facecolor(colors[sys_name])
            patch.set_alpha(0.7)
        ax.set_title(cls, fontsize=11)
        ax.set_ylabel("latency (s)")
        ax.grid(axis="y", linestyle=":", alpha=0.5)

    # Hide any unused axes.
    for idx in range(n, rows * cols):
        r, c = divmod(idx, cols)
        axes[r][c].axis("off")

    fig.suptitle("Latency comparison: GraphRAG vs Baseline", fontsize=13)
    fig.tight_layout()
    out = FIG_DIR / "fig_latency_comparison.png"
    fig.savefig(out, dpi=150)
    plt.close(fig)
    print(f"[visualize] Saved {out}")
    return out


def main() -> int:
    print("=" * 72)
    print(" Visualizing Ragas results")
    print("=" * 72)
    plot_metrics_by_class()
    plot_winrate_heatmap()
    plot_latency_comparison()
    print(f"Figures saved under: {FIG_DIR}")
    print("=" * 72)
    return 0


if __name__ == "__main__":
    sys.exit(main())
