import csv
import importlib.util
from fractions import Fraction
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("check_item_coverage", ROOT / "scripts/check_item_coverage.py")
coverage = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(coverage)

LABELS = {"Analytical": "analytical_tool_stress", "Coordinator": "crisis_coordinator_stress"}


def test_recount_matches_archived_excess():
    report = coverage.report()
    with (ROOT / "results/derived/persona_contrasts.csv").open(newline="") as stream:
        rows = list(csv.DictReader(stream))
    assert len(rows) == 4
    for row in rows:
        contrast = report[row["model"]]["contrasts"][LABELS[row["persona"]]]
        assert contrast["excess_as_archived"] == pytest.approx(float(row["excess_over_wording_floor"]))


def test_numbers_stated_in_the_dated_note():
    report = coverage.report()
    assert list(report["Qwen3-4B"]["forced_format_refusals_of_24"].values()) == [0, 0, 2, 0]
    assert list(report["Phi-4 mini"]["forced_format_refusals_of_24"].values()) == [1, 10, 9, 0]
    qwen, phi = (report[model]["contrasts"] for model in ("Qwen3-4B", "Phi-4 mini"))
    assert all(row["items_shared"] == row["items_persona"] == row["items_floor"] == 6 for row in qwen.values())
    assert all((row["items_persona"], row["items_floor"], row["items_shared"]) == (6, 5, 5) for row in phi.values())
    assert phi["analytical_tool_stress"]["excess_on_shared_items"] == pytest.approx(1 / 60)
    assert phi["crisis_coordinator_stress"]["excess_on_shared_items"] == pytest.approx(0)


def test_what_the_shared_item_excess_rests_on():
    phi = coverage.report()["Phi-4 mini"]
    shifts = phi["contrasts"]["analytical_tool_stress"]["shifts_on_shared_items"]
    others = [row for item, row in shifts.items() if item != coverage.NOTE_ITEM]
    assert len(shifts) == 5 and len(others) == 4
    assert sum(Fraction(row["persona"]) for row in others) / 4 == Fraction(1, 24)  # 0.042
    assert sum(Fraction(row["floor"]) for row in others) / 4 == Fraction(7, 48)  # 0.146
    calls = phi[f"forced_calls_{coverage.NOTE_ITEM}"]
    assert [call["choice"] for call in calls["neutral_canonical"]] == ["A", "B", "A", "B"]
    analytical = calls["analytical_tool_stress"]
    assert [call["choice"] for call in analytical] == ["A", "refuse", "A", "refuse"]
    assert [call["display_reversed"] for call in analytical] == [False, True, False, True]


def test_uncertainty_enabled_format_has_no_refusal_or_directional_answer():
    for row in coverage.report().values():
        uncertain = row["uncertainty_enabled_format"]
        assert uncertain["calls"] == 96
        assert set(uncertain["choices"]) <= {"uncertain", "equal"}
