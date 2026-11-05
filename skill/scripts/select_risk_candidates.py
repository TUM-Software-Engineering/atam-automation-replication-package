"""Select the decisions and refinements that need a risk analysis.

Usage: python select_risk_candidates.py <results-folder>

Reads `decisions.json`, `scenarios/*.json`, and `sensitivity_points/*.json` from the
results folder and writes `risk_candidates.json`:

    {
      "candidates": [
        {
          "decision_id": "ADR-4",
          "refinements": [
            {"refinement_id": "RF-6.2", "sensitivity_point_ids": ["SP-4-6.2"]}
          ]
        }
      ],
      "not_analyzed": ["ADR-1"]
    }

A decision is a candidate if it has at least one significant negative sensitivity
point. Its refinements are those that these sensitivity points affect (via their
scenarios). Decisions without significant negative sensitivity points are listed in
`not_analyzed`; they need no risk analysis.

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
    record_step,
    results_folder_from_args,
    run,
    significant,
    write_json,
)


def main():
    results = results_folder_from_args("risk-candidates")
    decisions = load_decisions(results)
    refinements = load_refinements_by_scenario(results)

    candidates = []
    not_analyzed = []
    for decision in decisions:
        points = load_sensitivity_points(results, decision["id"], refinements)
        affected = {}
        for point in significant(points):
            if point["impact"] < 0:
                affected.setdefault(refinements[point["scenario_id"]], []).append(point["id"])
        if not affected:
            not_analyzed.append(decision["id"])
            continue
        candidates.append({
            "decision_id": decision["id"],
            "refinements": [
                {"refinement_id": refinement_id, "sensitivity_point_ids": sorted(point_ids)}
                for refinement_id, point_ids in sorted(affected.items())
            ],
        })

    output = results / "risk_candidates.json"
    write_json(output, {"candidates": candidates, "not_analyzed": not_analyzed})
    record_step(results, "risk-candidates")
    assessments = sum(len(c["refinements"]) for c in candidates)
    print(
        f"{len(candidates)} of {len(decisions)} decisions need a risk analysis "
        f"({assessments} refinement assessments); not analyzed: {', '.join(not_analyzed) or 'none'}; "
        f"wrote {output}"
    )


if __name__ == "__main__":
    run(main)
