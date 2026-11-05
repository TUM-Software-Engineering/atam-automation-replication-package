"""Check the risk assessments, rank them, and split them into risks and non-risks.

Usage: python collect_risks.py <results-folder>

Reads `decisions.json`, `scenarios/*.json`, `sensitivity_points/*.json`,
`risk_candidates.json`, and `risk_assessments/*.json` from the results folder. Checks
that every candidate refinement was assessed exactly once and that the assessments are
consistent, then writes `risks.json` (risk level 1 and 2) and `non_risks.json` (risk
level 0). Both files conform to `schemas/risk-assessments.schema.json`.

Each assessment gets the `importance` of its most important scenario, i.e., the highest
importance among the scenarios of its sensitivity points. Risks are ranked by risk level
(high first), then by importance; non-risks by importance. Ties keep the order of
decisions and refinements.

Requires the `jsonschema` package in addition to the Python standard library.
"""

import sys
from pathlib import Path

sys.dont_write_bytecode = True  # keep the skill folder free of __pycache__
sys.path.insert(0, str(Path(__file__).resolve().parent))
from atam_results import (  # noqa: E402
    InvalidResult,
    check_risk_assessments,
    load_decisions,
    load_json,
    load_refinements_by_scenario,
    load_sensitivity_points,
    record_step,
    results_folder_from_args,
    run,
    write_json,
)

IMPORTANCE = ("High", "Medium", "Low")


def load_scenario_importance(results):
    """Map each scenario ID to its importance."""
    return {
        scenario["id"]: scenario["importance"]
        for path in sorted((results / "scenarios").glob("*.json"))
        for scenario in load_json(path)
    }


def risk_rank(assessment):
    return (-assessment["risk_level"], IMPORTANCE.index(assessment["importance"]))


def main():
    results = results_folder_from_args("risks")
    decision_ids = {decision["id"] for decision in load_decisions(results)}
    selection = load_json(results / "risk_candidates.json")
    refinements = load_refinements_by_scenario(results)
    importance = load_scenario_importance(results)

    assessments = []
    for candidate in selection["candidates"]:
        decision_id = candidate["decision_id"]
        path = results / "risk_assessments" / f"{decision_id}.json"
        if not path.exists():
            raise InvalidResult(f"missing risk assessments for {decision_id}: {path}")
        found = load_json(path)
        check_risk_assessments(found, candidate, decision_ids, path)
        scenario_of = {p["id"]: p["scenario_id"] for p in load_sensitivity_points(results, decision_id, refinements)}
        for assessment in found:
            levels = [importance[scenario_of[point_id]] for point_id in assessment["sensitivity_point_ids"]]
            assessment["importance"] = min(levels, key=IMPORTANCE.index)
        assessments.extend(sorted(found, key=lambda a: a["refinement_id"]))

    risks = sorted((a for a in assessments if a["risk_level"] > 0), key=risk_rank)
    non_risks = sorted((a for a in assessments if a["risk_level"] == 0),
                       key=lambda a: IMPORTANCE.index(a["importance"]))
    write_json(results / "risks.json", risks)
    write_json(results / "non_risks.json", non_risks)
    record_step(results, "risks")

    counts = ", ".join(f"{sum(a['risk_level'] == level for a in assessments)} with risk level {level}"
                       for level in (2, 1, 0))
    print(
        f"{len(assessments)} assessments ({counts}); "
        f"decisions without significant negative impacts: {', '.join(selection['not_analyzed']) or 'none'}; "
        f"wrote {results / 'risks.json'} and {results / 'non_risks.json'}"
    )


if __name__ == "__main__":
    run(main)
