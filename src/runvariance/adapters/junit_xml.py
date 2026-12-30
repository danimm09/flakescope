"""Import common JUnit XML reports without depending on a specific test framework.

The importer intentionally stores only test identity, final outcome, duration,
and failure evidence. It does not import system-out/system-err by default because
those streams frequently contain tokens, environment data, or other secrets.
"""

from __future__ import annotations

import codecs
import glob
import math
import re
import xml.etree.ElementTree as ET
from collections.abc import Iterable
from pathlib import Path

from runvariance.core.enums import AttemptStatus
from runvariance.core.exceptions import JUnitImportError
from runvariance.core.models import ExecutionAttempt, PhaseResult

MAX_REPORT_BYTES = 100 * 1024 * 1024
MAX_JUNIT_REPORTS = 10_000
_MAX_FAILURE_TEXT = 12_000
_FORBIDDEN_XML_DECLARATION = re.compile(rb"<!\s*(?:DOCTYPE|ENTITY)\b", re.IGNORECASE)


def _local_name(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def _duration(raw_value: str | None) -> float:
    if raw_value is None:
        return 0.0
    try:
        value = float(raw_value)
    except (TypeError, ValueError):
        return 0.0
    return value if math.isfinite(value) and value >= 0 else 0.0


def _case_identity(case: ET.Element) -> str:
    name = case.attrib.get("name", "").strip() or "<unnamed-test>"
    classname = case.attrib.get("classname", "").strip()
    return f"{classname}::{name}" if classname else name


def _contains_forbidden_declaration(raw: bytes) -> bool:
    """Detect DTD/entity declarations in common XML byte encodings."""
    if _FORBIDDEN_XML_DECLARATION.search(raw):
        return True
    if raw.startswith(b"\xff\xfe\x00\x00") or raw.startswith(b"\x00\x00\xfe\xff"):
        encoding = "utf-32"
    elif raw.startswith(b"\xff\xfe") or raw.startswith(b"\xfe\xff"):
        encoding = "utf-16"
    elif raw.startswith(b"\x00<"):
        encoding = "utf-16-be"
    elif raw.startswith(b"<\x00"):
        encoding = "utf-16-le"
    else:
        encoding = "utf-8-sig"
    try:
        text = raw.decode(encoding)
    except UnicodeDecodeError:
        return False
    return re.search(r"<!\s*(?:DOCTYPE|ENTITY)\b", text, re.IGNORECASE) is not None




def _xml_text_encoding(prefix: bytes) -> str:
    """Detect the XML-compatible UTF encoding from its BOM/signature."""
    if prefix.startswith(b"\xff\xfe\x00\x00") or prefix.startswith(b"\x00\x00\xfe\xff"):
        return "utf-32"
    if prefix.startswith((b"\xff\xfe", b"\xfe\xff")):
        return "utf-16"
    if prefix.startswith(b"\x00\x00\x00<"):
        return "utf-32-be"
    if prefix.startswith(b"<\x00\x00\x00"):
        return "utf-32-le"
    if prefix.startswith(b"\x00<\x00?"):
        return "utf-16-be"
    if prefix.startswith(b"<\x00?\x00"):
        return "utf-16-le"
    if prefix.startswith(b"\x00<"):
        return "utf-16-be"
    if prefix.startswith(b"<\x00"):
        return "utf-16-le"
    return "utf-8-sig"


def _file_contains_forbidden_declaration(path: Path) -> bool:
    """Scan XML incrementally so the safety check does not duplicate file memory."""
    declaration = re.compile(r"<!\s*(?:DOCTYPE|ENTITY)\b", re.IGNORECASE)
    with path.open("rb") as stream:
        prefix = stream.read(4)
        encoding = _xml_text_encoding(prefix)
        decoder = codecs.getincrementaldecoder(encoding)(errors="ignore")
        carry = ""
        chunk = prefix
        while chunk:
            text = carry + decoder.decode(chunk)
            if declaration.search(text):
                return True
            carry = text[-64:]
            chunk = stream.read(64 * 1024)
        tail = carry + decoder.decode(b"", final=True)
        return declaration.search(tail) is not None


def parse_junit_file(path: Path, run_index: int) -> list[ExecutionAttempt]:
    """Parse one JUnit XML file as one observed suite run using bounded memory."""
    try:
        size = path.stat().st_size
    except OSError as exc:
        raise JUnitImportError(f"Could not inspect JUnit report {path}: {exc}") from exc
    if size > MAX_REPORT_BYTES:
        raise JUnitImportError(
            f"JUnit report exceeds the {MAX_REPORT_BYTES // (1024 * 1024)} MiB safety limit: {path}"
        )

    try:
        if _file_contains_forbidden_declaration(path):
            raise JUnitImportError(f"DTD and entity declarations are not accepted in JUnit reports: {path}")
    except OSError as exc:
        raise JUnitImportError(f"Could not read JUnit report {path}: {exc}") from exc

    attempts: list[ExecutionAttempt] = []
    seen: set[str] = set()
    root: ET.Element | None = None
    stack: list[ET.Element] = []
    try:
        with path.open("rb") as stream:
            for event, element in ET.iterparse(stream, events=("start", "end")):
                if event == "start":
                    if root is None:
                        root = element
                        root_name = _local_name(root.tag)
                        if root_name not in {"testsuite", "testsuites"}:
                            raise JUnitImportError(
                                f"Unsupported XML root <{root_name}> in {path}; expected <testsuite> or <testsuites>."
                            )
                    stack.append(element)
                    continue

                if _local_name(element.tag) == "testcase":
                    nodeid = _case_identity(element)
                    if nodeid in seen:
                        raise JUnitImportError(
                            f"Duplicate testcase identity {nodeid!r} in {path}. "
                            "Export one final testcase record per test per report; retry details should be represented by the runner's final outcome."
                        )
                    seen.add(nodeid)
                    duration = _duration(element.attrib.get("time"))
                    children = {_local_name(child.tag): child for child in list(element)}
                    retry_markers = [
                        child for child in list(element)
                        if _local_name(child.tag).lower() in {
                            "flakyfailure", "flakyerror", "rerunfailure", "rerunerror"
                        }
                    ]
                    retry_failures: list[dict[str, str | None]] = []
                    for marker in retry_markers:
                        marker_name = _local_name(marker.tag)
                        marker_text = (marker.text or "").strip()[:_MAX_FAILURE_TEXT] or None
                        retry_failures.append({
                            "marker": marker_name,
                            "type": marker.attrib.get("type"),
                            "message": marker.attrib.get("message"),
                            "text": marker_text,
                        })

                    failure = children.get("failure")
                    error = children.get("error")
                    skipped = children.get("skipped")
                    if failure is not None or error is not None:
                        evidence = failure if failure is not None else error
                        assert evidence is not None
                        status = AttemptStatus.FAILED if failure is not None else AttemptStatus.ERROR
                        error_type = evidence.attrib.get("type") or None
                        error_message = evidence.attrib.get("message") or None
                        trace = (evidence.text or "").strip()[:_MAX_FAILURE_TEXT] or None
                        if error_message is None and trace:
                            error_message = next((line.strip() for line in trace.splitlines() if line.strip()), None)
                        phase_outcome = "failed" if status == AttemptStatus.FAILED else "error"
                        phases = [PhaseResult("total", phase_outcome, duration, trace or error_message)]
                    elif skipped is not None:
                        status = AttemptStatus.SKIPPED
                        reason = skipped.attrib.get("message") or (skipped.text or "").strip() or None
                        error_type = None
                        error_message = reason
                        trace = None
                        phases = [PhaseResult("total", "skipped", duration, reason)]
                    else:
                        status = AttemptStatus.PASSED
                        error_type = None
                        error_message = None
                        trace = None
                        phases = [PhaseResult("total", "passed", duration)]

                    attempts.append(
                        ExecutionAttempt(
                            nodeid=nodeid,
                            run_index=run_index,
                            status=status,
                            duration_seconds=duration,
                            phases=phases,
                            error_type=error_type,
                            error_message=error_message,
                            stacktrace=trace,
                            retry_count=len(retry_failures),
                            retry_failures=retry_failures,
                        )
                    )
                    # Remove processed testcases from their parent, not just
                    # clearing their contents: this keeps large suites bounded.
                    if len(stack) >= 2:
                        stack[-2].remove(element)
                    element.clear()
                elif _local_name(element.tag) == "testsuite" and element is not root:
                    if len(stack) >= 2:
                        stack[-2].remove(element)
                    element.clear()

                if stack:
                    stack.pop()
    except JUnitImportError:
        raise
    except ET.ParseError as exc:
        raise JUnitImportError(f"Invalid JUnit XML in {path}: {exc}") from exc
    except OSError as exc:
        raise JUnitImportError(f"Could not read JUnit report {path}: {exc}") from exc

    if root is None:
        raise JUnitImportError(f"Empty JUnit XML report: {path}")
    if not attempts:
        raise JUnitImportError(f"No <testcase> records were found in JUnit report: {path}")
    return attempts


def resolve_junit_paths(values: list[str]) -> list[Path]:
    """Resolve files, directories, and shell-style globs into a stable file list."""
    resolved: dict[str, Path] = {}
    for value in values:
        candidate = Path(value).expanduser()
        matches: Iterable[Path]
        if candidate.is_dir():
            matches = candidate.rglob("*.xml")
        elif candidate.is_file():
            matches = iter((candidate,))
        else:
            matches = (Path(match) for match in glob.iglob(value, recursive=True))
        for match in matches:
            if match.suffix.lower() != ".xml" or not match.is_file():
                continue
            try:
                absolute = match.resolve(strict=True)
            except OSError:
                continue
            resolved[str(absolute)] = absolute
            if len(resolved) > MAX_JUNIT_REPORTS:
                raise JUnitImportError(
                    f"JUnit input expands to more than {MAX_JUNIT_REPORTS} reports; split the import into smaller batches."
                )
    return [resolved[key] for key in sorted(resolved)]
