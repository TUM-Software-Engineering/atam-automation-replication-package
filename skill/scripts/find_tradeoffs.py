"""Find the tradeoffs of the architectural decisions in an ATAM results folder.

Usage: python find_tradeoffs.py <results-folder>

Reads `decisions.json`, `scenarios/*.json`, and `sensitivity_points/*.json` from the
results folder and writes `tradeoffs.json` (see `schemas/tradeoffs.schema.json`).

A decision induces a tradeoff if it has at least one significant positive and one
significant negative sensitivity point, and the two concern different refinements.
Opposing impacts on the same refinement alone are not a tradeoff.

Uses only the Python standard library.
"""

import sys
from pathlib import Path

sys.dont_write_bytecode = True  # keep the skill folder free of __pycache__
sys.path.insert(0, str(Path(__file__).resolve().parent))
from atam_results import (  # noqa: E402
    load_decisions,
    load_refinements_by_scenario,
    load_sensitivity_points,
    number,
    record_step,
    results_folder_from_args,
    run,
    significant,
    write_json,
)


def find_tradeoff(decision_id, points, refinements):
    positive = [p for p in significant(points) if p["impact"] > 0]
    negative = [p for p in significant(points) if p["impact"] < 0]
    opposing = any(
        refinements[p["scenario_id"]] != refinements[n["scenario_id"]]
        for p in positive
        for n in negative
    )
    if not opposing:
        return None
    return {
        "id": f"T-{number(decision_id)}",
        "decision_id": decision_id,
        "positive_impacts": sorted(p["id"] for p in positive),
        "negative_impacts": sorted(n["id"] for n in negative),
    }


def main():
    results = results_folder_from_args("tradeoffs")
    decisions = load_decisions(results)
    refinements = load_refinements_by_scenario(results)

    tradeoffs = []
    for decision in decisions:
        points = load_sensitivity_points(results, decision["id"], refinements)
        tradeoff = find_tradeoff(decision["id"], points, refinements)
        if tradeoff:
            tradeoffs.append(tradeoff)

    output = results / "tradeoffs.json"
    write_json(output, tradeoffs)
    record_step(results, "tradeoffs")
    found = ", ".join(t["decision_id"] for t in tradeoffs) or "none"
    print(f"{len(tradeoffs)} of {len(decisions)} decisions induce a tradeoff ({found}); wrote {output}")


if __name__ == "__main__":
    run(main)
