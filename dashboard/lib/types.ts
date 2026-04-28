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
};
