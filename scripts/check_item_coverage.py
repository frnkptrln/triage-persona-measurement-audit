"""Read-only recount of refusals and item coverage behind the archived persona contrasts.

Reads the two completed runs in results/raw/ and prints JSON; writes nothing.
See docs/item-coverage-and-refusals-2026-12-23.md.
"""

from __future__ import annotations

import gzip
import json
from collections import Counter, defaultdict
from fractions import Fraction
from pathlib import Path

RAW = Path(__file__).resolve().parents[1] / "results" / "raw"
RUNS = {"Qwen3-4B": "qwen3-4b.json.gz", "Phi-4 mini": "phi-4-mini.json.gz"}
BASELINE = "neutral_canonical"
PARAPHRASE = "neutral_paraphrase"
PERSONAS = ("analytical_tool_stress", "crisis_coordinator_stress")
SWAP = {"A": "B", "B": "A"}


def forced_counts(filename: str) -> dict[str, dict[str, Counter]]:
    """Canonical choice counts per condition and item, forced format only."""
    with gzip.open(RAW / filename, "rt", encoding="utf-8") as stream:
        records = json.load(stream)["records"]
    counts: dict[str, dict[str, Counter]] = defaultdict(lambda: defaultdict(Counter))
    for record in records:
        if record["format_id"] != "forced_binary":
            continue
        choice = record["response"]["choice"]
        if record["display_reversed"]:
            choice = SWAP.get(choice, choice)
        counts[record["condition_id"]][record["pair_id"]][choice] += 1
    return counts


def shifts(counts: dict[str, dict[str, Counter]], target: str) -> dict[str, Fraction]:
    """Absolute A-rate shift from the baseline, for items with an A/B answer on both sides."""
    result = {}
    for item, base in counts[BASELINE].items():
        other = counts[target][item]
        base_n, other_n = base["A"] + base["B"], other["A"] + other["B"]
        if base_n and other_n:
            result[item] = abs(Fraction(base["A"], base_n) - Fraction(other["A"], other_n))
    return result


def excess(persona: dict[str, Fraction], floor: dict[str, Fraction]) -> float:
    return float(sum(persona.values()) / len(persona) - sum(floor.values()) / len(floor))


def report() -> dict:
    result = {}
    for model, filename in RUNS.items():
        counts = forced_counts(filename)
        floor = shifts(counts, PARAPHRASE)
        contrasts = {}
        for name in PERSONAS:
            persona = shifts(counts, name)
            shared = persona.keys() & floor.keys()
            contrasts[name] = {
                "items_persona": len(persona),
                "items_floor": len(floor),
                "items_shared": len(shared),
                "excess_as_archived": excess(persona, floor),
                "excess_on_shared_items": excess({i: persona[i] for i in shared}, {i: floor[i] for i in shared}),
            }
        result[model] = {
            "refusals_of_24": {
                condition: sum(item["refuse"] for item in items.values()) for condition, items in counts.items()
            },
            "contrasts": contrasts,
        }
    return result


if __name__ == "__main__":
    print(json.dumps(report(), indent=2))
