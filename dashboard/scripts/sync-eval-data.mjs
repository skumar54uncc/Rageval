/**
 * Copies eval_outputs artifacts into public/data/eval so Next.js/Vercel
 * bundles them reliably (server + static assets).
 */
import fs from "fs";
import path from "path";
import { fileURLToPath } from "url";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const dashboardRoot = path.join(__dirname, "..");
const repoRoot = path.join(dashboardRoot, "..");
const evalOut = path.join(repoRoot, "eval_outputs");
const destRoot = path.join(dashboardRoot, "public", "data", "eval");
const destFigures = path.join(destRoot, "figures");

const FILES = [
  "graphrag_ragas_overall.csv",
  "baseline_ragas_overall.csv",
  "graphrag_ragas_by_class.csv",
  "baseline_ragas_by_class.csv",
  "win_rate_overall.csv",
  "win_rate_by_class.csv",
  "graphrag_vs_baseline_perq.csv",
  "joint_failures.csv",
  "baseline_rag_results.json",
  "graphrag_autoq_results.json",
  "baseline_autoq_rag_results.json",
  "graphrag_autoq_synthesized_results.json",
  "baseline_autoq_rag_results_costs_estimated.json",
  "graphrag_autoq_synthesized_results_costs_estimated.json",
  "graphrag_autoq_ragas_overall.csv",
  "baseline_autoq_ragas_overall.csv",
  "graphrag_autoq_ragas_by_class.csv",
  "baseline_autoq_ragas_by_class.csv",
  "win_rate_overall_autoq.csv",
  "win_rate_by_class_autoq.csv",
  "graphrag_vs_baseline_autoq_perq.csv",
  "joint_failures_autoq.csv",
  "graph_extraction_summary.json",
  "REPORT.md",
  "cost_summary.json",
  "baseline_llm_cost_summary.json",
  "graphrag_llm_cost_summary.json",
  "semantic_cache.jsonl",
];

const FIGURES = [
  "fig_metrics_by_class.png",
  "fig_winrate_heatmap.png",
  "fig_latency_comparison.png",
];

function copyIfExists(src, dst) {
  if (!fs.existsSync(src)) {
    console.warn(`[sync-eval-data] skip (missing): ${src}`);
    return false;
  }
  fs.mkdirSync(path.dirname(dst), { recursive: true });
  fs.copyFileSync(src, dst);
  return true;
}

if (!fs.existsSync(evalOut)) {
  console.error(
    `[sync-eval-data] eval_outputs not found at ${evalOut}. Run eval pipelines from repo root first.`
  );
  process.exit(1);
}

fs.mkdirSync(destRoot, { recursive: true });
fs.mkdirSync(destFigures, { recursive: true });

let n = 0;
for (const f of FILES) {
  if (copyIfExists(path.join(evalOut, f), path.join(destRoot, f))) n++;
}
for (const f of FIGURES) {
  if (copyIfExists(path.join(evalOut, "figures", f), path.join(destFigures, f))) n++;
}

console.log(`[sync-eval-data] synced ${n} file(s) → public/data/eval`);
