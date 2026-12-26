from __future__ import annotations

from collections import Counter
from runvariance.analysis.classifier import classify_failure
from runvariance.core.models import ExecutionAttempt


def summarize_failure_patterns(attempts: list[ExecutionAttempt]) -> list[dict[str, object]]:
    counts: Counter[str] = Counter()
    examples: dict[str, str] = {}
    for attempt in attempts:
        if attempt.status.value not in {"FAILED", "TIMEOUT"}:
            continue
        category, explanation = classify_failure(attempt)
        if category:
            counts[category] += 1
            examples.setdefault(category, explanation or "")
    return [{"category": key, "count": count, "explanation": examples[key]} for key, count in counts.most_common()]
