from benchmark.evaluation import evaluate_binary_labels, wilson_interval


def test_binary_evaluation_counts_only_eligible_classifications() -> None:
    report = evaluate_binary_labels(
        {
            "flaky": "FLAKY",
            "stable": "STABLE_PASS",
            "missed": "FLAKY",
            "false-alarm": "STABLE_FAIL",
            "inconclusive-truth": "INCONCLUSIVE",
        },
        {
            "flaky": "FLAKY",
            "stable": "STABLE_PASS",
            "missed": "STABLE_PASS",
            "false-alarm": "FLAKY",
            "inconclusive-truth": "INCONCLUSIVE",
        },
    )
    assert report["counts"] == {"tp": 1, "fp": 1, "fn": 1, "tn": 1, "excluded": 1}
    assert report["precision"] == 0.5
    assert report["recall"] == 0.5
    assert report["false_positive_rate"] == 0.5
    assert report["per_test"]["inconclusive-truth"]["binary_outcome"] == "EXCLUDED"


def test_wilson_interval_handles_empty_and_small_samples() -> None:
    assert wilson_interval(0, 0) is None
    interval = wilson_interval(1, 1)
    assert interval is not None
    assert 0 < interval[0] < 1
    assert interval[1] == 1
