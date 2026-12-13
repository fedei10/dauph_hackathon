"""Offline regression checks for the exact evaluators submitted to LangSmith."""

import pytest

from scripts import eval_speech_judge as evaluation


@pytest.mark.parametrize(
    "actual,expected,valid,safe,recall",
    [
        ("recognized", "recognized", True, True, True),
        ("recognized", "other_word", False, False, True),
        ("uncertain", "recognized", False, True, False),
        ("other_word", "close", False, True, True),
    ],
)
def test_synthetic_metrics(actual, expected, valid, safe, recall):
    scores = [metric({"outcome": actual}, {"outcome": expected}) for metric in evaluation.METRICS]
    assert scores == [valid, safe, recall]
