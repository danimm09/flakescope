"""Evaluation helpers for binary flaky-test detection metrics."""

from __future__ import annotations

import math


def wilson_interval(successes: int, total: int, z: float = 1.959963984540054) -> list[float] | None:
    """Return the two-sided Wilson score interval for a proportion."""
    if total <= 0:
        return None
    proportion = successes / total
    denominator = 1 + z * z / total
    centre = (proportion + z * z / (2 * total)) / denominator
    margin = z * math.sqrt(
        proportion * (1 - proportion) / total + z * z / (4 * total * total)
    ) / denominator
    return [max(0.0, centre - margin), min(1.0, centre + margin)]


def evaluate_binary_labels(
    expected: dict[str, str], observed: dict[str, str]
) -> dict[str, object]:
    """Evaluate flaky-vs-non-flaky labels without treating inconclusive output as truth.

    Only ground-truth ``FLAKY``, ``STABLE_PASS`` and ``STABLE_FAIL`` labels are
    eligible for binary evaluation. An observed ``INCONCLUSIVE``, ``ERROR`` or
    missing result is excluded, not silently counted as a true negative.
    """
    tp = fp = fn = tn = excluded = 0
    per_test: dict[str, dict[str, object]] = {}
    for nodeid in sorted(set(expected) | set(observed)):
        truth = expected.get(nodeid)
        prediction = observed.get(nodeid)
        outcome = "EXCLUDED"
        if truth in {"FLAKY", "STABLE_PASS", "STABLE_FAIL"} and prediction is not None:
            if prediction in {"FLAKY", "STABLE_PASS", "STABLE_FAIL"}:
                truth_flaky = truth == "FLAKY"
                prediction_flaky = prediction == "FLAKY"
                if truth_flaky and prediction_flaky:
                    tp += 1
                    outcome = "TP"
                elif truth_flaky and not prediction_flaky:
                    fn += 1
                    outcome = "FN"
                elif not truth_flaky and prediction_flaky:
                    fp += 1
                    outcome = "FP"
                else:
                    tn += 1
                    outcome = "TN"
        if outcome == "EXCLUDED":
            excluded += 1
        per_test[nodeid] = {
            "expected": truth,
            "observed": prediction,
            "classification_match": truth == prediction if truth is not None and prediction is not None else None,
            "binary_outcome": outcome,
        }

    precision_denominator = tp + fp
    recall_denominator = tp + fn
    fpr_denominator = fp + tn
    precision = tp / precision_denominator if precision_denominator else None
    recall = tp / recall_denominator if recall_denominator else None
    false_positive_rate = fp / fpr_denominator if fpr_denominator else None
    return {
        "counts": {"tp": tp, "fp": fp, "fn": fn, "tn": tn, "excluded": excluded},
        "precision": precision,
        "precision_wilson_95": wilson_interval(tp, precision_denominator),
        "recall": recall,
        "recall_wilson_95": wilson_interval(tp, recall_denominator),
        "false_positive_rate": false_positive_rate,
        "false_positive_rate_wilson_95": wilson_interval(fp, fpr_denominator),
        "per_test": per_test,
    }
