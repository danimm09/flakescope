from __future__ import annotations

from pathlib import Path

from jinja2 import Environment, FileSystemLoader

from runvariance.analysis.classifier import classify_failure
from runvariance.analysis.fingerprints import extract_fingerprints
from runvariance.analysis.patterns import summarize_failure_patterns
from runvariance.core.models import AnalysisSession

_TEMPLATE_DIR = Path(__file__).parent / "templates"


def write_html_report(session: AnalysisSession, destination: Path) -> Path:
    destination.parent.mkdir(parents=True, exist_ok=True)
    environment = Environment(
        loader=FileSystemLoader(_TEMPLATE_DIR),
        autoescape=True,
    )
    template = environment.get_template("report.html.j2")
    tests = []
    all_attempts = []
    from runvariance.analysis.recommendations import recommendations_for
    for test in session.test_analyses:
        item = test.to_dict()
        item["recommendations"] = recommendations_for(test)
        for attempt, raw_attempt in zip(test.attempt_results, item["attempt_results"], strict=True):
            category, explanation = classify_failure(attempt)
            raw_attempt["failure_category"] = category
            raw_attempt["failure_explanation"] = explanation
            all_attempts.append(attempt)
        tests.append(item)
    fingerprints = extract_fingerprints(
        session.test_analyses,
        session_platform=session.platform,
        session_python_version=session.python_version,
        session_source_revision=session.source_revision,
        session_started_at=session.started_at,
    )
    html = template.render(session=session, tests=tests, counts=session.summary(),
                           failure_patterns=summarize_failure_patterns(all_attempts),
                           fingerprints=fingerprints)
    destination.write_text(html, encoding="utf-8")
    return destination
