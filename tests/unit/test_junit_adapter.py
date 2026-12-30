from pathlib import Path

import pytest

from runvariance.adapters.junit_xml import parse_junit_file, resolve_junit_paths
from runvariance.core.enums import AttemptStatus
from runvariance.core.exceptions import JUnitImportError


def test_parse_junit_namespace_failures_skips_and_durations(tmp_path: Path) -> None:
    report = tmp_path / "run.xml"
    report.write_text(
        '''<?xml version="1.0"?>
        <testsuites xmlns="urn:example:junit">
          <testsuite name="sample">
            <testcase classname="tests.auth" name="test_login" time="0.25" />
            <testcase classname="tests.auth" name="test_payment" time="0.5">
              <failure type="AssertionError" message="amount mismatch">assert amount == 10</failure>
            </testcase>
            <testcase classname="tests.auth" name="test_skip" time="0.0">
              <skipped message="optional dependency unavailable" />
            </testcase>
          </testsuite>
        </testsuites>''',
        encoding="utf-8",
    )

    attempts = parse_junit_file(report, run_index=3)

    assert [attempt.nodeid for attempt in attempts] == [
        "tests.auth::test_login", "tests.auth::test_payment", "tests.auth::test_skip"
    ]
    assert [attempt.status for attempt in attempts] == [
        AttemptStatus.PASSED, AttemptStatus.FAILED, AttemptStatus.SKIPPED
    ]
    assert attempts[1].error_type == "AssertionError"
    assert attempts[1].error_message == "amount mismatch"
    assert attempts[1].stacktrace == "assert amount == 10"
    assert attempts[0].duration_seconds == 0.25
    assert attempts[0].phases[0].phase == "total"


def test_junit_error_is_not_misclassified_as_assertion_failure(tmp_path: Path) -> None:
    report = tmp_path / "error.xml"
    report.write_text(
        '<testsuite><testcase classname="suite" name="test_crash" time="0.3">'
        '<error type="RuntimeError" message="worker crashed">RuntimeError: worker crashed</error>'
        '</testcase></testsuite>',
        encoding="utf-8",
    )
    attempt = parse_junit_file(report, run_index=1)[0]
    assert attempt.status == AttemptStatus.ERROR
    assert attempt.error_type == "RuntimeError"
    assert attempt.phases[0].phase == "total"


def test_rejects_doctype_and_entity_declarations(tmp_path: Path) -> None:
    report = tmp_path / "unsafe.xml"
    report.write_text(
        '<!DOCTYPE testsuite [<!ENTITY x "expanded">]>'
        '<testsuite><testcase name="&x;" /></testsuite>',
        encoding="utf-8",
    )
    with pytest.raises(JUnitImportError, match="DTD and entity"):
        parse_junit_file(report, run_index=1)


def test_rejects_duplicate_test_identity_within_a_run(tmp_path: Path) -> None:
    report = tmp_path / "duplicate.xml"
    report.write_text(
        '<testsuite><testcase classname="suite" name="test_x" />'
        '<testcase classname="suite" name="test_x" /></testsuite>',
        encoding="utf-8",
    )
    with pytest.raises(JUnitImportError, match="Duplicate testcase"):
        parse_junit_file(report, run_index=1)


def test_resolves_files_directories_and_globs(tmp_path: Path) -> None:
    reports = tmp_path / "reports"
    reports.mkdir()
    (reports / "run-2.xml").write_text('<testsuite><testcase name="b" /></testsuite>', encoding="utf-8")
    (reports / "run-1.xml").write_text('<testsuite><testcase name="a" /></testsuite>', encoding="utf-8")
    (reports / "notes.txt").write_text("not a report", encoding="utf-8")

    resolved = resolve_junit_paths([str(reports / "*.xml"), str(reports)])

    assert [path.name for path in resolved] == ["run-1.xml", "run-2.xml"]


def test_rejects_utf16_doctype_and_entity_declarations(tmp_path: Path) -> None:
    report = tmp_path / "unsafe-utf16.xml"
    xml = '<?xml version="1.0" encoding="UTF-16"?><!DOCTYPE testsuite [<!ENTITY x "boom">]><testsuite><testcase name="&x;" /></testsuite>'
    report.write_bytes(xml.encode("utf-16"))
    with pytest.raises(JUnitImportError, match="DTD and entity"):
        parse_junit_file(report, run_index=1)


def test_rejects_reports_over_size_limit(tmp_path: Path, monkeypatch) -> None:
    import runvariance.adapters.junit_xml as junit_xml

    report = tmp_path / "large.xml"
    report.write_text('<testsuite><testcase name="test" /></testsuite>', encoding="utf-8")
    monkeypatch.setattr(junit_xml, "MAX_REPORT_BYTES", 8)
    with pytest.raises(JUnitImportError, match="safety limit"):
        parse_junit_file(report, run_index=1)


def test_junit_retry_markers_are_preserved_as_flaky_evidence(tmp_path: Path) -> None:
    from runvariance.adapters.junit_xml import parse_junit_file
    from runvariance.analysis.detector import analyze_attempts

    report = tmp_path / "retry.xml"
    report.write_text(
        "<testsuite><testcase classname='auth' name='test_login' time='0.4'>"
        "<flakyFailure type='AssertionError' message='first attempt failed'>assert token</flakyFailure>"
        "</testcase></testsuite>",
        encoding="utf-8",
    )
    attempts = parse_junit_file(report, run_index=1)
    assert attempts[0].status.value == "PASSED"
    assert attempts[0].retry_count == 1
    assert attempts[0].retry_failures[0]["marker"] == "flakyFailure"
    analysis = analyze_attempts(attempts, minimum_runs=5, runs_completed=1)[0]
    assert analysis.status.value == "FLAKY"


def test_junit_final_failure_remains_failed_with_retry_metadata(tmp_path: Path) -> None:
    from runvariance.adapters.junit_xml import parse_junit_file

    report = tmp_path / "retry-final-fail.xml"
    report.write_text(
        "<testsuite><testcase classname='auth' name='test_login'>"
        "<rerunFailure message='retry failed'>trace</rerunFailure>"
        "<failure message='final failure'>last trace</failure>"
        "</testcase></testsuite>",
        encoding="utf-8",
    )
    attempt = parse_junit_file(report, run_index=1)[0]
    assert attempt.status.value == "FAILED"
    assert attempt.retry_count == 1
    assert attempt.error_message == "final failure"



def test_streaming_parser_handles_large_suite_and_utf16_safely(tmp_path: Path) -> None:
    report = tmp_path / "many-tests.xml"
    cases = "".join(
        f'<testcase classname="suite" name="test_{index}" time="0.001" />'
        for index in range(2500)
    )
    report.write_text(f'<testsuites><testsuite>{cases}</testsuite></testsuites>', encoding="utf-8")
    attempts = parse_junit_file(report, run_index=4)
    assert len(attempts) == 2500
    assert attempts[0].nodeid == "suite::test_0"
    assert attempts[-1].nodeid == "suite::test_2499"


def test_streaming_parser_handles_utf16_without_doctype(tmp_path: Path) -> None:
    report = tmp_path / "valid-utf16.xml"
    xml = '<?xml version="1.0" encoding="UTF-16"?><testsuite><testcase classname="a" name="ok" /></testsuite>'
    report.write_bytes(xml.encode("utf-16"))
    attempts = parse_junit_file(report, run_index=1)
    assert len(attempts) == 1
    assert attempts[0].nodeid == "a::ok"



def test_junit_import_caps_number_of_resolved_reports(tmp_path: Path, monkeypatch) -> None:
    import runvariance.adapters.junit_xml as junit_xml

    reports = tmp_path / "many"
    reports.mkdir()
    for index in range(3):
        (reports / f"{index}.xml").write_text(
            f'<testsuite><testcase name="test_{index}" /></testsuite>', encoding="utf-8"
        )
    monkeypatch.setattr(junit_xml, "MAX_JUNIT_REPORTS", 2)
    with pytest.raises(JUnitImportError, match="more than 2 reports"):
        resolve_junit_paths([str(reports)])


def test_node_test_junit_report_with_direct_testcases_under_testsuites(tmp_path: Path) -> None:
    """Node.js node:test emits testcase elements directly under testsuites."""
    report = tmp_path / "node-test.xml"
    report.write_text(
        """<testsuites>
          <testcase name="north" time="0.002202" classname="test" file="checks.test.mjs"/>
          <testcase name="south" time="0.000315" classname="test" file="checks.test.mjs"/>
          <testcase name="east" time="0.000158" classname="test" file="checks.test.mjs"/>
          <testcase name="west" time="0.000107" classname="test" file="checks.test.mjs"/>
        </testsuites>""",
        encoding="utf-8",
    )

    attempts = parse_junit_file(report, run_index=2)

    assert [attempt.nodeid for attempt in attempts] == [
        "test::north", "test::south", "test::east", "test::west"
    ]
    assert [attempt.status for attempt in attempts] == [
        AttemptStatus.PASSED, AttemptStatus.PASSED, AttemptStatus.PASSED, AttemptStatus.PASSED
    ]
    assert [attempt.duration_seconds for attempt in attempts] == [
        0.002202, 0.000315, 0.000158, 0.000107
    ]
