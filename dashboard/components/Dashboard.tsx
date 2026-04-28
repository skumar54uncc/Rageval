"use client";

import type { DashboardSnapshot } from "@/lib/types";
import { buildInsights, executiveHeadline } from "@/lib/insights";
import { METRIC_KEYS, METRIC_LABELS } from "@/lib/metrics";
import { DatasetToggle } from "@/components/Shell";
import { ThemeToggle } from "@/components/theme-toggle";
import { Card } from "@/components/ui/card";
import { KpiDeck } from "@/components/KpiDeck";
import { MetricCompareChart } from "@/components/charts/MetricCompareChart";
import { WinRateBars } from "@/components/charts/WinRateBars";
import { ClassHeatmap } from "@/components/charts/ClassHeatmap";
import { ClassGroupedBars } from "@/components/charts/ClassGroupedBars";

type Props = { snapshot: DashboardSnapshot };

export function Dashboard({ snapshot: s }: Props) {
  const insights = buildInsights(s);
  const headline = executiveHeadline(s);

  return (
    <div className="min-h-screen pb-16">
      <header className="sticky top-0 z-30 border-b border-zinc-200/90 bg-white/90 backdrop-blur-md dark:border-zinc-800/90 dark:bg-zinc-950/90">
        <div className="mx-auto flex max-w-6xl flex-col gap-3 px-4 py-3 sm:flex-row sm:items-center sm:justify-between lg:px-6">
          <div>
            <p className="text-[11px] font-medium uppercase tracking-[0.12em] text-zinc-500">
              Offline evaluation
            </p>
            <h1 className="text-lg font-semibold tracking-tight text-zinc-900 dark:text-zinc-100 sm:text-xl">
              GraphRAG benchmarks
            </h1>
          </div>
          <div className="flex flex-wrap items-center gap-2 sm:justify-end">
            <DatasetToggle active={s.preset} />
            <ThemeToggle />
          </div>
        </div>
      </header>

      <main className="mx-auto max-w-6xl space-y-10 px-4 pt-10 lg:space-y-12 lg:px-6">
        <section className="border-l-2 border-blue-600 pl-5 dark:border-blue-500">
          <p className="text-[13px] font-medium text-zinc-600 dark:text-zinc-500">Executive summary</p>
          <p className="mt-2 max-w-3xl text-sm leading-relaxed text-zinc-800 dark:text-zinc-300">
            {headline}
          </p>
          <p className="mt-3 text-xs text-zinc-500 dark:text-zinc-600">{s.note}</p>
        </section>

        <Card
          title="Metric overview"
          description="Means from Ragas aggregates; deltas and wins from pairwise compare versus baseline vector RAG."
        >
          <KpiDeck snapshot={s} />
        </Card>

        <div className="grid gap-6 lg:grid-cols-12">
          <div className="lg:col-span-7">
            <Card
              title="Ragas scores (mean)"
              description="Same four metrics across both systems · judge-model configuration matches eval/README."
            >
              <MetricCompareSnapshot snapshot={s} />
            </Card>
          </div>
          <div className="lg:col-span-5">
            <Card
              title="Head-to-head win rate"
              description="Share of pairwise wins after tie band · see compare_graphrag_vs_baseline logic."
            >
              <WinRateBars rows={s.winOverall} />
            </Card>
          </div>
        </div>

        <div className="grid gap-6 lg:grid-cols-2">
          <Card
            title="By AutoQ query class · faithfulness & relevancy"
            description="Condensed slice for readability · full quadruple in Overview chart."
          >
            <ClassGroupedBars rows={s.byClass} />
          </Card>
          <Card
            title="Win density · class × metric"
            description={<>Cells = GraphRAG win rate ({METRIC_KEYS.length}-metric coverage).</>}
          >
            <ClassHeatmap rows={s.winByClass} />
          </Card>
        </div>

        <Card
          title="Findings"
          description="Derived from aggregates only — qualitative checks for demos and reports."
        >
          <div className="grid gap-6 md:grid-cols-2">
            {insights.map((i) => (
              <InsightRow key={`${i.title}-${i.body.slice(0, 40)}`} insight={i} />
            ))}
          </div>
        </Card>

        <div className="grid gap-6 lg:grid-cols-3">
          <div className="lg:col-span-1">
            <Card title="Neo4j extraction snapshot" description="Synced graph_extraction_summary.json.">
              <KgCard kg={s.kg} />
            </Card>
          </div>
          <div className="lg:col-span-2">
            <FailuresCard failures={s.jointFailures.slice(0, 20)} />
          </div>
        </div>

        <Card
          title="Evaluation figures"
          description="matplotlib exports bundled with pipeline output."
          bleed
        >
          <FiguresStrip figures={s.figures} />
        </Card>

        <footer className="border-t border-zinc-200 pt-8 text-[11px] leading-relaxed text-zinc-500 dark:border-zinc-800 dark:text-zinc-600">
          Static bundle from{" "}
          <code className="rounded border border-zinc-200 bg-zinc-100 px-1.5 py-0.5 font-mono text-zinc-600 dark:border-zinc-800 dark:bg-zinc-900 dark:text-zinc-500">
            eval_outputs/
          </code>
          … sync via{" "}
          <code className="rounded border border-zinc-200 bg-zinc-100 px-1.5 py-0.5 font-mono text-zinc-600 dark:border-zinc-800 dark:bg-zinc-900 dark:text-zinc-500">
            npm run sync-data
          </code>
          . Not connected to OTLP/Prometheus{" "}
          <span className="text-zinc-400 dark:text-zinc-700">—</span> offline eval only.
        </footer>
      </main>
    </div>
  );
}

function InsightRow({
  insight,
}: {
  insight: { title: string; body: string; tone: string };
}) {
  const border =
    insight.tone === "positive"
      ? "border-l-emerald-600 dark:border-l-emerald-500"
      : insight.tone === "negative"
        ? "border-l-rose-600 dark:border-l-rose-500"
        : insight.tone === "warning"
          ? "border-l-amber-600 dark:border-l-amber-500"
          : "border-l-zinc-400 dark:border-l-zinc-600";

  return (
    <div className={`flex flex-col gap-1 border-l-2 py-1 pl-5 ${border}`}>
      <h3 className="text-sm font-medium text-zinc-900 dark:text-zinc-200">{insight.title}</h3>
      <p className="text-xs leading-relaxed text-zinc-600 dark:text-zinc-500">{insight.body}</p>
    </div>
  );
}

function MetricCompareSnapshot({ snapshot }: { snapshot: DashboardSnapshot }) {
  const g = Object.fromEntries(snapshot.ragasGraph.map((m) => [m.metric, m.mean]));
  const b = Object.fromEntries(snapshot.ragasBaseline.map((m) => [m.metric, m.mean]));
  const data = METRIC_KEYS.map((k) => ({
    metric: METRIC_LABELS[k] ?? k,
    graphrag: Number(g[k] ?? 0),
    baseline: Number(b[k] ?? 0),
  }));
  return <MetricCompareChart data={data} />;
}

function KgCard({ kg }: { kg: DashboardSnapshot["kg"] }) {
  if (!kg) {
    return (
      <p className="text-sm text-zinc-600 dark:text-zinc-500">
        Nothing synced — run extraction audit pipeline and sync-data.
      </p>
    );
  }

  const rows = [
    ["Domain", kg.domain],
    ["Chunks", String(kg.total_chunks ?? "—")],
    ["Claims", String(kg.total_claims ?? "—")],
    ["Entity nodes", String(kg.total_entity_nodes ?? "—")],
  ] as const;

  return (
    <dl className="space-y-0 divide-y divide-zinc-200 rounded-md border border-zinc-200 dark:divide-zinc-800 dark:border-zinc-800/80">
      {rows.map(([k, v]) => (
        <div key={k} className="flex items-baseline justify-between gap-6 px-3 py-2.5">
          <dt className="text-[11px] font-medium uppercase tracking-wide text-zinc-600 dark:text-zinc-600">
            {k}
          </dt>
          <dd className="font-mono text-xs tabular-nums text-zinc-900 dark:text-zinc-200">{v}</dd>
        </div>
      ))}
      {kg.entity_labels?.length ? (
        <div className="border-t border-zinc-200 px-3 py-2 dark:border-zinc-800">
          <p className="text-[11px] font-medium uppercase tracking-wide text-zinc-600 dark:text-zinc-600">
            Labels
          </p>
          <ul className="mt-2 max-h-44 space-y-1 overflow-auto text-[11px]">
            {kg.entity_labels.slice(0, 10).map((e) => (
              <li key={e.label} className="flex justify-between gap-2 text-zinc-600 dark:text-zinc-400">
                <span className="truncate font-mono text-zinc-800 dark:text-zinc-300">{e.label}</span>
                <span className="shrink-0 tabular-nums text-zinc-500 dark:text-zinc-500">{e.cnt}</span>
              </li>
            ))}
          </ul>
        </div>
      ) : null}
    </dl>
  );
}

function FailuresCard({
  failures,
}: {
  failures: DashboardSnapshot["jointFailures"];
}) {
  if (failures.length === 0) {
    return (
      <Card title="Joint low-score overlap" description="Faithfulness · relevancy joint filter.">
        <p className="text-sm text-zinc-600 dark:text-zinc-500">None in this slice.</p>
      </Card>
    );
  }

  return (
    <Card
      title="Joint low-score overlap"
      description={`From joint_failures*.csv (${failures.length} shown).`}
    >
      <div className="max-h-[min(360px,60vh)] overflow-auto rounded-md border border-zinc-200 dark:border-zinc-800">
        <table className="w-full border-collapse text-left text-xs">
          <thead className="sticky top-0 z-10 bg-white dark:bg-zinc-950">
            <tr className="border-b border-zinc-200 text-[11px] font-medium uppercase tracking-wide text-zinc-500 dark:border-zinc-800 dark:text-zinc-500">
              <th scope="col" className="px-3 py-2.5 font-medium">
                ID
              </th>
              <th scope="col" className="px-3 py-2.5 font-medium">
                Class
              </th>
              <th scope="col" className="px-3 py-2.5 font-medium">
                Question
              </th>
            </tr>
          </thead>
          <tbody>
            {failures.map((f) => (
              <tr
                key={f.id}
                className="border-b border-zinc-200/90 last:border-0 hover:bg-zinc-50 dark:border-zinc-800/70 dark:hover:bg-zinc-900/40"
              >
                <td className="align-top whitespace-nowrap px-3 py-2 font-mono text-zinc-600 dark:text-zinc-400">
                  {f.id}
                </td>
                <td className="align-top whitespace-nowrap px-3 py-2 font-mono text-zinc-600 dark:text-zinc-500">
                  {f.class}
                </td>
                <td className="px-3 py-2 leading-snug text-zinc-700 dark:text-zinc-400">{f.question}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </Card>
  );
}

function FiguresStrip({
  figures,
}: {
  figures: DashboardSnapshot["figures"];
}) {
  const items = [
    { title: "Metrics by class", src: figures.metricsByClass },
    { title: "Win-rate heatmap", src: figures.winrateHeatmap },
    { title: "Latency comparison", src: figures.latency },
  ];

  return (
    <div className="grid gap-px bg-zinc-200 dark:bg-zinc-800 sm:grid-cols-3">
      {items.map((it) => (
        <figure key={it.title} className="bg-white dark:bg-zinc-950">
          <figcaption className="border-b border-zinc-200 px-5 py-2.5 text-[11px] font-medium uppercase tracking-wide text-zinc-600 dark:border-zinc-800 dark:text-zinc-600">
            {it.title}
          </figcaption>
          <div className="bg-zinc-50 p-3 dark:bg-zinc-900/40">
            {/* eslint-disable-next-line @next/next/no-img-element */}
            <img
              src={it.src}
              alt=""
              role="presentation"
              className="h-auto w-full object-contain"
              loading="lazy"
            />
          </div>
        </figure>
      ))}
    </div>
  );
}
