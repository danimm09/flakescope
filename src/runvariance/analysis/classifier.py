from __future__ import annotations

import re
from runvariance.core.models import ExecutionAttempt

_ERROR_PATTERN = re.compile(r"(?:E\s+|^)([A-Za-z_][\w.]*(?:Error|Exception|Failure))(?::|$)", re.MULTILINE)


def classify_failure(attempt: ExecutionAttempt) -> tuple[str | None, str | None]:
    """Infer a broad failure category from captured evidence, not root cause."""
    text = "\n".join(phase.error_text or "" for phase in attempt.phases)
    lowered = text.lower()
    if attempt.status.value == "TIMEOUT" or "timeout" in lowered or "timed out" in lowered:
        return "TIMEOUT", "Execution exceeded its configured time limit."
    if any(token in lowered for token in ("connectionerror", "connection refused", "connectionreseterror", "network is unreachable")):
        return "NETWORK", "The captured failure contains a network-related signal."
    if any(token in lowered for token in ("memoryerror", "too many open files", "no space left", "resource temporarily unavailable")):
        return "RESOURCE", "The captured failure contains a resource-related signal."
    if "assert" in lowered or "assertionerror" in lowered:
        return "ASSERTION", "An assertion-related failure was observed."
    match = _ERROR_PATTERN.search(text)
    if match:
        return "EXCEPTION", f"An exception-like error ({match.group(1)}) was captured."
    if attempt.status.value == "FAILED":
        return "UNKNOWN", "A test failure was observed; available evidence did not identify a category."
    return None, None
