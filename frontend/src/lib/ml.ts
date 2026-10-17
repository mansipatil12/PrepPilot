/** Plain-English names for the model features (docs/AI_CONCEPTS_PLAN.md §5.1). */
export const FEATURE_LABELS: Record<string, string> = {
  prior_accuracy_topic: "Past accuracy on the topic",
  baseline_mastery: "Mastery estimate (formula)",
  question_difficulty: "Question difficulty",
  days_since_last_practice: "Days since last practice",
  prior_attempts_topic: "Questions answered so far",
  attempt_index: "Attempt number",
  self_rating: "Self-rating",
  confidence: "How sure you were",
  time_spent_seconds: "Time spent per answer",
};

export function featureLabel(feature: string): string {
  return FEATURE_LABELS[feature] ?? feature.replaceAll("_", " ");
}

/** `confusion_matrix` is `[[TN, FP], [FN, TP]]`. */
export function confusionCounts(matrix: number[][]) {
  const [[tn, fp], [fn, tp]] = matrix;
  return { tn, fp, fn, tp, total: tn + fp + fn + tp };
}
