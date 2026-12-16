from __future__ import annotations

from pathlib import Path

from runvariance.adapters.junit_xml import parse_junit_file

FIXTURES = Path(__file__).resolve().parent.parent / "fixtures" / "junit"

EXPECTED: dict[str, list[tuple[str, str]]] = {
    "pytest-single-run.xml": [
        ("test_math::test_addition", "PASSED"),
        ("test_math::test_division_by_zero", "FAILED"),
        ("test_math::test_skipped_one", "SKIPPED"),
    ],
    "jest-junit-single-run.xml": [
        ("UserService.test::creates a user", "PASSED"),
        ("UserService.test::validates email", "FAILED"),
        ("UserService.test::hashes password", "PASSED"),
    ],
    "maven-surefire-single-run.xml": [
        ("com.example.AccountServiceTest::testDeposit", "PASSED"),
        ("com.example.AccountServiceTest::testWithdrawOverDraft", "FAILED"),
        ("com.example.AccountServiceTest::testGetBalance", "PASSED"),
    ],
    "gradle-single-run.xml": [
        ("com.example.AccountServiceTest::testDeposit", "PASSED"),
        ("com.example.AccountServiceTest::testWithdrawOverDraft", "FAILED"),
        ("com.example.AccountServiceTest::testGetBalance", "PASSED"),
    ],
    "gotestsum-single-run.xml": [
        ("CalcTest::TestAdd", "PASSED"),
        ("CalcTest::TestDivideByZero", "FAILED"),
        ("CalcTest::TestMultiply", "PASSED"),
    ],
    "cargo-nextest-single-run.xml": [
        ("calc::tests::test_add", "PASSED"),
        ("calc::tests::test_panic", "FAILED"),
        ("calc::tests::test_sub", "PASSED"),
    ],
    "dotnet-junit-single-run.xml": [
        ("MyProject.Tests.MathTest::Test_Add", "PASSED"),
        ("MyProject.Tests.MathTest::Test_DivideByZero", "FAILED"),
        ("MyProject.Tests.MathTest::Test_Multiply", "PASSED"),
    ],
}


def test_parse_real_runner_junit_dialects() -> None:
    """Every JUnit dialect exported by a real runner parses into the expected identity and outcome."""
    for filename, expected in EXPECTED.items():
        attempts = parse_junit_file(FIXTURES / filename, run_index=1)
        by_node = {attempt.nodeid: attempt.status.value for attempt in attempts}
        assert set(by_node) == {nodeid for nodeid, _ in expected}, filename
        for nodeid, status in expected:
            assert by_node[nodeid] == status, f"{filename}: {nodeid} expected {status}"


def test_parse_real_runner_durations_are_preserved() -> None:
    attempts = parse_junit_file(FIXTURES / "pytest-single-run.xml", run_index=1)
    by_node = {attempt.nodeid: attempt for attempt in attempts}
    assert by_node["test_math::test_addition"].duration_seconds == 0.10
    assert by_node["test_math::test_division_by_zero"].duration_seconds == 0.05
    assert by_node["test_math::test_division_by_zero"].error_type == "ZeroDivisionError"
