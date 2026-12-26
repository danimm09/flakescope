import json
from pathlib import Path

from runvariance.analysis.classifier import classify_failure
from runvariance.analysis.patterns import summarize_failure_patterns
from runvariance.core.models import AnalysisSession


def write_json_report(session: AnalysisSession, destination: Path) -> Path:
    destination.parent.mkdir(parents=True, exist_ok=True)
    payload = session.to_dict()
    all_attempts = []
    for test, test_payload in zip(session.test_analyses, payload["tests"], strict=True):
        for attempt, attempt_payload in zip(test.attempt_results, test_payload["attempt_results"], strict=True):
            category, explanation = classify_failure(attempt)
            attempt_payload["failure_category"] = category
            attempt_payload["failure_explanation"] = explanation
            all_attempts.append(attempt)
    payload["failure_patterns"] = summarize_failure_patterns(all_attempts)
    destination.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return destination
