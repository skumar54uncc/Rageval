import type { MetricKey } from "./metrics";

export type DatasetPreset = "handwritten" | "autoq";

export type ScoreBlock = Record<MetricKey, number | null>;

export type ByClassRow = {
  class: string;
  n: number;
  scores: { graphrag: ScoreBlock; baseline: ScoreBlock };
};

export type MetricOverall = { metric: string; mean: number; n: number };

export type WinOverallRow = {
  metric: string;
  n: number;
  wins: number;
  losses: number;
  ties: number;
  graphrag_win_rate: number;
  graphrag_mean: number | null;
  baseline_mean: number | null;
  mean_delta: number | null;
};

export type WinByClassRow = {
  class: string;
  n: number;
  metrics: Record<
    MetricKey,
    {
      winRate: number | null;
      wins?: number;
      losses?: number;
      ties?: number;
    }
  >;
};

export type PerQuestionRow = {
  id: string;
  class: string;
  question: string;
  graphrag: ScoreBlock;
  baseline: ScoreBlock;
  outcomes: Record<MetricKey, string>;
};

export type JointFailureRow = {
  id: string;
  class: string;
  question: string;
  graphrag: ScoreBlock;
  baseline: ScoreBlock;
};

export type KGSummary = {
  domain: string;
  total_entity_nodes?: number;
  total_chunks?: number;
  total_claims?: number;
  entity_labels?: { label: string; cnt: number }[];
  relationship_types?: { rel_type: string; cnt: number }[];
  top_entities_by_degree?: { name?: string; degree?: number }[];
};

export type DashboardSnapshot = {
  preset: DatasetPreset;
  note: string;
  generatedAt: string;
  ragasGraph: MetricOverall[];
  ragasBaseline: MetricOverall[];
  byClass: ByClassRow[];
  winOverall: WinOverallRow[];
  winByClass: WinByClassRow[];
  perQuestion: PerQuestionRow[];
  jointFailures: JointFailureRow[];
  kg: KGSummary | null;
  figures: {
    metricsByClass: string;
    winrateHeatmap: string;
    latency: string;
  };
  llmSummary?: {
    baseline?: {
      system: string;
      n_requests: number;
      total_llm_cost_usd: number;
      avg_llm_latency_seconds?: number | null;
      avg_retrieval_latency_seconds?: number | null;
      cached_hits?: number;
    };
    graphrag?: {
      system: string;
      n_requests: number;
      total_llm_cost_usd: number;
      avg_llm_latency_seconds?: number | null;
      avg_retrieval_latency_seconds?: number | null;
      cached_hits?: number;
    };
  };
  rawGraphResults?: any[];
  rawBaselineResults?: any[];
  costSummary?: {
    estimated: boolean;
    files: Record<string, { n_rows: number; estimated_cost_usd: number }>;
    total_cost_usd: number;
    total_queries: number;
    mean_cost_per_query_usd?: number;
  };
};
