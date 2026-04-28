import fs from "fs/promises";
import path from "path";

import { METRIC_KEYS } from "./metrics";
import { parseCsv, parseNumber, rowsToRecords } from "./csv";
import type {
  ByClassRow,
  DashboardSnapshot,
  DatasetPreset,
  JointFailureRow,
  KGSummary,
  MetricOverall,
  PerQuestionRow,
  ScoreBlock,
  WinByClassRow,
  WinOverallRow,
} from "./types";

const DATA_DIR = path.join(process.cwd(), "public", "data", "eval");

async function readText(rel: string): Promise<string> {
  return fs.readFile(path.join(DATA_DIR, rel), "utf-8");
}

async function readJson<T>(rel: string): Promise<T> {
  const raw = await readText(rel);
  return JSON.parse(raw) as T;
}

async function fileExists(rel: string): Promise<boolean> {
  try {
    await fs.access(path.join(DATA_DIR, rel));
    return true;
  } catch {
    return false;
  }
}

function emptyScores(): ScoreBlock {
  return {
    faithfulness: null,
    answer_relevancy: null,
    llm_context_precision_with_reference: null,
    context_entity_recall: null,
  };
}

function rowToScores(rec: Record<string, string>): ScoreBlock {
  return {
    faithfulness: parseNumber(rec.faithfulness),
    answer_relevancy: parseNumber(rec.answer_relevancy),
    llm_context_precision_with_reference: parseNumber(
      rec.llm_context_precision_with_reference,
    ),
    context_entity_recall: parseNumber(rec.context_entity_recall),
  };
}

function parseByClassFile(text: string): ByClassRow[] {
  const recs = rowsToRecords(parseCsv(text));
  return recs.map((rec) => ({
    class: rec.class,
    n: parseNumber(rec.n) ?? 0,
    scores: {
      graphrag: rowToScores(rec),
      baseline: emptyScores(),
    },
  }));
}

function mergeByClass(graph: ByClassRow[], base: ByClassRow[]): ByClassRow[] {
  const m = new Map<string, ByClassRow>();
  for (const r of graph) {
    m.set(r.class, {
      class: r.class,
      n: r.n,
      scores: { graphrag: r.scores.graphrag, baseline: emptyScores() },
    });
  }
  for (const r of base) {
    const cur = m.get(r.class);
    if (!cur) {
      m.set(r.class, {
        class: r.class,
        n: r.n,
        scores: { graphrag: emptyScores(), baseline: r.scores.graphrag },
      });
    } else {
      cur.scores.baseline = r.scores.graphrag;
    }
  }
  return Array.from(m.values()).sort((a, b) => a.class.localeCompare(b.class));
}

function parseRagasOverall(text: string): MetricOverall[] {
  const recs = rowsToRecords(parseCsv(text));
  return recs.map((r) => ({
    metric: r.metric,
    mean: parseNumber(r.mean) ?? 0,
    n: parseNumber(r.n) ?? 0,
  }));
}

function parseWinOverall(text: string): WinOverallRow[] {
  const recs = rowsToRecords(parseCsv(text));
  return recs.map((r) => ({
    metric: r.metric,
    n: parseNumber(r.n) ?? 0,
    wins: parseNumber(r.wins) ?? 0,
    losses: parseNumber(r.losses) ?? 0,
    ties: parseNumber(r.ties) ?? 0,
    graphrag_win_rate: parseNumber(r.graphrag_win_rate) ?? 0,
    graphrag_mean: parseNumber(r.graphrag_mean),
    baseline_mean: parseNumber(r.baseline_mean),
    mean_delta: parseNumber(r.mean_delta),
  }));
}

function parseWinByClass(text: string): WinByClassRow[] {
  const rows = parseCsv(text);
  if (rows.length < 2) return [];
  const header = rows[0];
  const data = rows.slice(1);
  const out: WinByClassRow[] = [];
  for (const row of data) {
    const rec: Record<string, string> = {};
    header.forEach((h, i) => {
      rec[h] = row[i] ?? "";
    });
    const cls = rec.class;
    const n = parseNumber(rec.n) ?? 0;
    const metrics = {} as WinByClassRow["metrics"];
    for (const key of METRIC_KEYS) {
      metrics[key] = {
        winRate: parseNumber(rec[key]),
        wins: parseNumber(rec[`${key}__wins`]) ?? undefined,
        losses: parseNumber(rec[`${key}__losses`]) ?? undefined,
        ties: parseNumber(rec[`${key}__ties`]) ?? undefined,
      };
    }
    out.push({ class: cls, n, metrics });
  }
  return out;
}

function parsePerQuestion(text: string): PerQuestionRow[] {
  const recs = rowsToRecords(parseCsv(text));
  return recs.map((r) => ({
    id: r.id,
    class: r.class,
    question: r.user_input,
    graphrag: {
      faithfulness: parseNumber(r.graphrag_faithfulness),
      answer_relevancy: parseNumber(r.graphrag_answer_relevancy),
      llm_context_precision_with_reference: parseNumber(
        r.graphrag_llm_context_precision_with_reference,
      ),
      context_entity_recall: parseNumber(r.graphrag_context_entity_recall),
    },
    baseline: {
      faithfulness: parseNumber(r.baseline_faithfulness),
      answer_relevancy: parseNumber(r.baseline_answer_relevancy),
      llm_context_precision_with_reference: parseNumber(
        r.baseline_llm_context_precision_with_reference,
      ),
      context_entity_recall: parseNumber(r.baseline_context_entity_recall),
    },
    outcomes: {
      faithfulness: r.outcome_faithfulness ?? "",
      answer_relevancy: r.outcome_answer_relevancy ?? "",
      llm_context_precision_with_reference:
        r.outcome_llm_context_precision_with_reference ?? "",
      context_entity_recall:
        r.outcome_context_entity_recall ?? "",
    },
  }));
}

function perQToJoint(p: PerQuestionRow): JointFailureRow {
  return {
    id: p.id,
    class: p.class,
    question: p.question,
    graphrag: p.graphrag,
    baseline: p.baseline,
  };
}

const FILES: Record<
  DatasetPreset,
  {
    graphOverall: string;
    baseOverall: string;
    graphByClass: string;
    baseByClass: string;
    winOverall: string;
    winByClass: string;
    perQ: string;
    joint: string;
  }
> = {
  handwritten: {
    graphOverall: "graphrag_ragas_overall.csv",
    baseOverall: "baseline_ragas_overall.csv",
    graphByClass: "graphrag_ragas_by_class.csv",
    baseByClass: "baseline_ragas_by_class.csv",
    winOverall: "win_rate_overall.csv",
    winByClass: "win_rate_by_class.csv",
    perQ: "graphrag_vs_baseline_perq.csv",
    joint: "joint_failures.csv",
  },
  autoq: {
    graphOverall: "graphrag_autoq_ragas_overall.csv",
    baseOverall: "baseline_autoq_ragas_overall.csv",
    graphByClass: "graphrag_autoq_ragas_by_class.csv",
    baseByClass: "baseline_autoq_ragas_by_class.csv",
    winOverall: "win_rate_overall_autoq.csv",
    winByClass: "win_rate_by_class_autoq.csv",
    perQ: "graphrag_vs_baseline_autoq_perq.csv",
    joint: "joint_failures_autoq.csv",
  },
};

export async function loadDashboardSnapshot(
  preset: DatasetPreset,
): Promise<DashboardSnapshot> {
  const f = FILES[preset];

  const required = [
    f.graphOverall,
    f.baseOverall,
    f.graphByClass,
    f.baseByClass,
    f.winOverall,
    f.winByClass,
    f.perQ,
  ];
  for (const name of [...required]) {
    if (!(await fileExists(name))) {
      throw new Error(
        `Missing ${path.join(DATA_DIR, name)} — run scripts from repo: cd dashboard && npm run sync-data`,
      );
    }
  }

  const gOverall = parseRagasOverall(await readText(f.graphOverall));
  const bOverall = parseRagasOverall(await readText(f.baseOverall));
  const gClass = parseByClassFile(await readText(f.graphByClass));
  const bClass = parseByClassFile(await readText(f.baseByClass));
  const mergedClass = mergeByClass(gClass, bClass);

  let kg: KGSummary | null = null;
  if (await fileExists("graph_extraction_summary.json")) {
    kg = await readJson<KGSummary>("graph_extraction_summary.json");
  }

  const perQuestion = parsePerQuestion(await readText(f.perQ));
  const jointFailures = (await fileExists(f.joint))
    ? parsePerQuestion(await readText(f.joint)).map(perQToJoint)
    : [];

  const note =
    preset === "autoq"
      ? "AutoQ-synthesized queries (coverage across AutoQ-style classes)."
      : "Benchmark hand-written queries (30 items).";

  return {
    preset,
    note,
    generatedAt: new Date().toISOString(),
    ragasGraph: gOverall,
    ragasBaseline: bOverall,
    byClass: mergedClass,
    winOverall: parseWinOverall(await readText(f.winOverall)),
    winByClass: parseWinByClass(await readText(f.winByClass)),
    perQuestion,
    jointFailures,
    kg,
    figures: {
      metricsByClass: "/data/eval/figures/fig_metrics_by_class.png",
      winrateHeatmap: "/data/eval/figures/fig_winrate_heatmap.png",
      latency: "/data/eval/figures/fig_latency_comparison.png",
    },
  };
}
