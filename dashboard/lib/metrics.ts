export const METRIC_LABELS: Record<string, string> = {
  faithfulness: "Faithfulness",
  answer_relevancy: "Answer relevancy",
  llm_context_precision_with_reference: "Context precision",
  context_entity_recall: "Context entity recall",
};

export const METRIC_KEYS = [
  "faithfulness",
  "answer_relevancy",
  "llm_context_precision_with_reference",
  "context_entity_recall",
] as const;

export type MetricKey = (typeof METRIC_KEYS)[number];
