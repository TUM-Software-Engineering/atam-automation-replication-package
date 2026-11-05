"""Shared helpers for the scripts that process an ATAM results folder.

The checks raise `InvalidResult`. Scripts that stop at the first problem wrap their
`main` in `run`; the validator catches the exception per file and reports all problems.

Uses the Python standard library; schema checks additionally need the `jsonschema`
package, which is imported only when a schema is checked.
"""

import hashlib
import json
import sys
from datetime import datetime
from pathlib import Path

SKILL_FOLDER = Path(__file__).resolve().parent.parent

RUN_FILE = "run.json"

# The steps recorded in run.json, in process order, with their SKILL.md step number and output files.
STEPS = {
    "decisions": ("2", ["decisions.json"]),
    "quality-attributes": ("3", ["quality_attributes.json"]),
    "scenarios": ("4", ["scenarios/*.json"]),
    "sensitivity-points": ("5.1", ["raw/sensitivity_points/*.json"]),
    "merge-sensitivity-points": ("5.3", ["sensitivity_points/*.json"]),
    "tradeoffs": ("6", ["tradeoffs.json"]),
    "risk-candidates": ("7", ["risk_candidates.json"]),
    "risk-assessments": ("8", ["risk_assessments/*.json"]),
    "risks": ("9", ["risks.json", "non_risks.json"]),
}
STEP_ORDER = list(STEPS)

# The earlier steps whose results each step reads directly
DEPENDENCIES = {
    "decisions": [],
    "quality-attributes": [],
    "scenarios": ["quality-attributes"],
    "sensitivity-points": ["decisions", "scenarios"],
    "merge-sensitivity-points": ["sensitivity-points"],
    "tradeoffs": ["merge-sensitivity-points"],
    "risk-candidates": ["merge-sensitivity-points"],
    "risk-assessments": ["risk-candidates"],
    "risks": ["risk-assessments"],
}


def upstream(step):
    """All steps whose results `step` depends on, directly or indirectly."""
    found = set()
    for dependency in DEPENDENCIES[step]:
        found |= {dependency} | upstream(dependency)
    return found


class InvalidResult(Exception):
    """A result file is missing, malformed, or inconsistent with other results."""


def fail(message):
    sys.exit(f"{Path(sys.argv[0]).stem}: {message}")


def run(main):
    try:
        main()
    except InvalidResult as error:
        fail(str(error))


def results_folder_from_args(step):
    """The results folder of a script that performs `step`; the earlier steps must be completed."""
    if len(sys.argv) != 2:
        fail(f"usage: python {Path(sys.argv[0]).name} <results-folder>")
    results = Path(sys.argv[1])
    check_earlier_steps_completed(load_run(results), step)
    return results


# run.json: written only by the scripts, never by hand

def now():
    return datetime.now().astimezone().isoformat(timespec="seconds")


def fingerprint(files, base):
    """A SHA-256 over the relative paths and contents of `files`."""
    digest = hashlib.sha256()
    for path in sorted(files, key=lambda f: f.relative_to(base).as_posix()):
        digest.update(path.relative_to(base).as_posix().encode("utf-8") + b"\0")
        digest.update(path.read_bytes() + b"\0")
    return f"sha256:{digest.hexdigest()}"


def step_fingerprint(results, step):
    files = {path for pattern in STEPS[step][1] for path in results.glob(pattern) if path.is_file()}
    return fingerprint(files, results)


def skill_fingerprint():
    files = [SKILL_FOLDER / "SKILL.md"]
    files += [p for folder in ("prompts", "schemas", "scripts") for p in (SKILL_FOLDER / folder).rglob("*")
              if p.is_file() and "__pycache__" not in p.parts]
    return fingerprint(files, SKILL_FOLDER)


def load_run(results):
    path = results / RUN_FILE
    if not path.exists():
        raise InvalidResult(f"{path} is missing; start the run with run_state.py start")
    return load_json(path)


def check_earlier_steps_completed(run, step):
    for earlier in STEP_ORDER[:STEP_ORDER.index(step)]:
        if earlier not in run["steps"]:
            raise InvalidResult(
                f"step {earlier} (SKILL.md step {STEPS[earlier][0]}) is not completed; complete it before step {step}")


def stale_files(results, step, run):
    """Files of `step` that are older than the completion of a step they depend on, i.e., based on outdated results."""
    earlier = [run["steps"][s]["completed"] for s in upstream(step) if s in run["steps"]]
    if not earlier:
        return []
    cutoff = int(max(datetime.fromisoformat(t) for t in earlier).timestamp())
    files = {path for pattern in STEPS[step][1] for path in results.glob(pattern) if path.is_file()}
    return sorted(path for path in files if path.stat().st_mtime < cutoff)


def completed_steps(results, run):
    """The steps that are recorded and whose files are unchanged, in order, and the problem with the next step, if any."""
    completed = []
    for step in STEP_ORDER:
        record = run["steps"].get(step)
        if record is None:
            return completed, None
        if record["fingerprint"] != step_fingerprint(results, step):
            return completed, f"the files of step {step} changed after it was completed; it and all later steps must be redone"
        completed.append(step)
    return completed, None


def record_step(results, step):
    """Record a completed step. If its files changed since an earlier record, later steps and the
    completion of the run become stale."""
    run = load_run(results)
    check_earlier_steps_completed(run, step)
    steps = run["steps"]
    current = step_fingerprint(results, step)
    if step in steps and steps[step]["fingerprint"] == current:
        return
    for later in STEP_ORDER[STEP_ORDER.index(step) + 1:]:
        steps.pop(later, None)
    steps[step] = {"completed": now(), "fingerprint": current}
    run["steps"] = {s: steps[s] for s in STEP_ORDER if s in steps}
    run["completed"] = None
    write_json(results / RUN_FILE, run)


def record_validation_failure(results, step, problems):
    run = load_run(results)
    run["validation_failures"].append({"step": step, "time": now(), "problems": problems})
    write_json(results / RUN_FILE, run)


def load_json(path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise InvalidResult(f"missing file {path}") from None
    except json.JSONDecodeError as error:
        raise InvalidResult(f"invalid JSON in {path}: {error}") from None


def write_json(path, data):
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8", newline="\n")


def load_schema(name):
    return json.loads((SKILL_FOLDER / "schemas" / name).read_text(encoding="utf-8"))


def schema_errors(instance, schema):
    try:
        import jsonschema
    except ImportError:
        fail("this script needs the jsonschema package; install it with: python -m pip install jsonschema")
    validator = jsonschema.Draft202012Validator(schema)
    return [
        f"{'/'.join(str(part) for part in error.absolute_path) or '(root)'}: {error.message}"
        for error in sorted(validator.iter_errors(instance), key=lambda e: list(map(str, e.absolute_path)))
    ]


def check_schema(instance, schema_name, path):
    errors = schema_errors(instance, load_schema(schema_name))
    if errors:
        more = f" (and {len(errors) - 3} more)" if len(errors) > 3 else ""
        raise InvalidResult(f"{path} does not conform to {schema_name}: {'; '.join(errors[:3])}{more}")


def number(entity_id):
    """The number part of an ID, used to generate the IDs of child artifacts (e.g. ADR-4 -> 4)."""
    return entity_id.split("-", 1)[1]


def load_decisions(results):
    path = results / "decisions.json"
    decisions = load_json(path)
    ids = [decision.get("id") for decision in decisions]
    if None in ids:
        raise InvalidResult(f"decision without id in {path}")
    if len(ids) != len(set(ids)):
        raise InvalidResult(f"duplicate decision IDs in {path}")
    return decisions


def load_refinements_by_scenario(results):
    """Map each scenario ID to the ID of its refinement."""
    refinements = {}
    files = sorted((results / "scenarios").glob("*.json"))
    if not files:
        raise InvalidResult(f"no scenario files in {results / 'scenarios'}")
    for path in files:
        for scenario in load_json(path):
            if "id" not in scenario or "refinement_id" not in scenario:
                raise InvalidResult(f"scenario without id or refinement_id in {path}")
            if scenario["id"] in refinements:
                raise InvalidResult(f"duplicate scenario {scenario['id']} in {path}")
            refinements[scenario["id"]] = scenario["refinement_id"]
    return refinements


def check_sensitivity_point(point, decision_id, refinements, path):
    if not isinstance(point, dict):
        raise InvalidResult(f"{path} does not contain a sensitivity point object")
    for field in ("id", "decision_id", "scenario_id", "impact", "reasoning"):
        if field not in point:
            raise InvalidResult(f"sensitivity point without {field} in {path}")
    if point["decision_id"] != decision_id:
        raise InvalidResult(f"{point['id']} in {path} belongs to {point['decision_id']}, not {decision_id}")
    if point["scenario_id"] not in refinements:
        raise InvalidResult(f"{point['id']} in {path} references unknown scenario {point['scenario_id']}")
    expected_id = f"SP-{number(decision_id)}-{number(point['scenario_id'])}"
    if point["id"] != expected_id:
        raise InvalidResult(f"{point['id']} in {path} should have the ID {expected_id}")
    impact = point["impact"]
    if not isinstance(impact, int) or isinstance(impact, bool) or not -2 <= impact <= 2:
        raise InvalidResult(f"{point['id']} in {path} has an invalid impact: {impact!r}")


def load_sensitivity_points(results, decision_id, refinements):
    path = results / "sensitivity_points" / f"{decision_id}.json"
    if not path.exists():
        raise InvalidResult(f"missing sensitivity points for {decision_id}: {path}")
    points = load_json(path)
    seen = set()
    for point in points:
        check_sensitivity_point(point, decision_id, refinements, path)
        if point["id"] in seen:
            raise InvalidResult(f"duplicate sensitivity point {point['id']} in {path}")
        seen.add(point["id"])
    return points


def significant(points):
    """The sensitivity points with an impact other than 0 (see SKILL.md, step 5)."""
    return [point for point in points if point["impact"] != 0]


def check_risk_assessments(assessments, candidate, decision_ids, path):
    """Check the risk assessments of one candidate decision (see risk_candidates.json)."""
    check_schema(assessments, "risk-assessments.schema.json", path)
    decision_id = candidate["decision_id"]
    expected_points = {r["refinement_id"]: r["sensitivity_point_ids"] for r in candidate["refinements"]}

    for assessment in assessments:
        label = assessment["id"]
        if assessment["decision_id"] != decision_id:
            raise InvalidResult(f"{label} in {path} belongs to {assessment['decision_id']}, not {decision_id}")
        refinement_id = assessment["refinement_id"]
        if refinement_id not in expected_points:
            raise InvalidResult(
                f"{label} in {path} assesses {refinement_id}, which is not a candidate refinement of {decision_id}")
        expected_id = f"RA-{number(decision_id)}-{number(refinement_id)}"
        if label != expected_id:
            raise InvalidResult(f"{label} in {path} should have the ID {expected_id}")
        if sorted(assessment["sensitivity_point_ids"]) != expected_points[refinement_id]:
            raise InvalidResult(
                f"{label} in {path} must reference exactly {', '.join(expected_points[refinement_id])}")
        for mitigating_id in assessment["mitigating_decision_ids"]:
            if mitigating_id not in decision_ids or mitigating_id == decision_id:
                raise InvalidResult(f"{label} in {path} names an invalid mitigating decision: {mitigating_id}")

    assessed = [a["refinement_id"] for a in assessments]
    if len(assessed) != len(set(assessed)):
        raise InvalidResult(f"a refinement is assessed more than once in {path}")
    missing = set(expected_points) - set(assessed)
    if missing:
        raise InvalidResult(f"{path} lacks assessments for {', '.join(sorted(missing))}")
