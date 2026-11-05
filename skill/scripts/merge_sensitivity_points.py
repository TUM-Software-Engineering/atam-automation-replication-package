"""Merge the sensitivity points of the impact analysis into one file per decision.

Usage: python merge_sensitivity_points.py <results-folder>

Reads `decisions.json`, `scenarios/*.json`, and `raw/sensitivity_points/*.json` from the
results folder. Each raw file holds the sensitivity point of one (decision, scenario)
pair and is named after its ID (e.g. `SP-4-2.3.json`). Checks that every pair was
analyzed exactly once, then writes `sensitivity_points/<decision-id>.json` for every
decision (see `schemas/sensitivity-point.schema.json`).

If pairs are missing, the script lists all of them and writes nothing, so that the
missing analyses can be run before merging again.

Requires the `jsonschema` package in addition to the Python standard library.
"""

import sys
from pathlib import Path

sys.dont_write_bytecode = True  # keep the skill folder free of __pycache__
sys.path.insert(0, str(Path(__file__).resolve().parent))
from atam_results import (  # noqa: E402
    InvalidResult,
    check_schema,
    check_sensitivity_point,
    load_decisions,
    load_json,
    load_refinements_by_scenario,
    number,
    record_step,
    results_folder_from_args,
    run,
    write_json,
)


def main():
    results = results_folder_from_args("merge-sensitivity-points")
    decisions = load_decisions(results)
    refinements = load_refinements_by_scenario(results)
    raw = results / "raw" / "sensitivity_points"

    expected = {
        f"SP-{number(d['id'])}-{number(s)}": (d["id"], s)
        for d in decisions
        for s in refinements
    }
    found = {path.stem: path for path in raw.glob("*.json")}

    unexpected = sorted(set(found) - set(expected))
    if unexpected:
        raise InvalidResult(f"raw files that match no (decision, scenario) pair in {raw}: {', '.join(unexpected)}")
    missing = sorted(set(expected) - set(found))
    if missing:
        raise InvalidResult(f"{len(missing)} of {len(expected)} sensitivity points are missing in {raw}: {', '.join(missing)}")

    by_decision = {d["id"]: [] for d in decisions}
    for point_id, (decision_id, scenario_id) in expected.items():
        path = found[point_id]
        point = load_json(path)
        check_schema(point, "sensitivity-point.schema.json", path)
        check_sensitivity_point(point, decision_id, refinements, path)
        if point["scenario_id"] != scenario_id:
            raise InvalidResult(f"{path} holds the sensitivity point for {point['scenario_id']}, not {scenario_id}")
        by_decision[decision_id].append(point)

    output = results / "sensitivity_points"
    output.mkdir(exist_ok=True)
    for decision_id, points in by_decision.items():
        write_json(output / f"{decision_id}.json", points)
    record_step(results, "merge-sensitivity-points")
    print(f"merged {len(expected)} sensitivity points for {len(decisions)} decisions into {output}")


if __name__ == "__main__":
    run(main)
