"""Validate the results of one step of the ATAM process.

Usage: python validate_results.py <results-folder> <step>
       python validate_results.py --schemas

Steps and the files they validate:
    decisions           decisions.json (step 2)
    quality-attributes  quality_attributes.json (step 3)
    scenarios           scenarios/<QA-id>.json, one per quality attribute (step 4)
    sensitivity-points  raw/sensitivity_points/<SP-id>.json, one per (decision, scenario) pair (step 5.1)
    risk-assessments    risk_assessments/<decision-id>.json, one per risk candidate (step 8)

Each file is checked against its schema and against the results of earlier steps:
IDs match their reference fields, referenced IDs exist, and no file is missing or
unexpected. All problems are reported at once, so that every faulty file can be
regenerated before validating again. A step is only validated if the results of the
steps it depends on are valid.

The earlier steps must be completed (see `run.json`). Files that are older than the
completion of a step they depend on are reported as outdated. If the validation
passes, the step is recorded as completed in `run.json`; if it fails, the number of
problems is logged there as a validation failure. Run the validation only after the
step's loop has finished, not for each file.

`--schemas` checks the schemas themselves and validates their `examples`.

Requires the `jsonschema` package in addition to the Python standard library.
"""

import sys
from pathlib import Path

sys.dont_write_bytecode = True  # keep the skill folder free of __pycache__
sys.path.insert(0, str(Path(__file__).resolve().parent))
from atam_results import (  # noqa: E402
    SKILL_FOLDER,
    InvalidResult,
    check_earlier_steps_completed,
    check_risk_assessments,
    check_schema,
    check_sensitivity_point,
    fail,
    load_json,
    load_run,
    load_schema,
    number,
    record_step,
    record_validation_failure,
    schema_errors,
    stale_files,
)

# The fixed QA IDs, as listed in prompts/extract-quality-attributes.md
ISO_CHARACTERISTICS = {
    "QA-1": "Functional Suitability",
    "QA-2": "Performance Efficiency",
    "QA-3": "Compatibility",
    "QA-4": "Interaction Capability",
    "QA-5": "Reliability",
    "QA-6": "Security",
    "QA-7": "Maintainability",
    "QA-8": "Flexibility",
    "QA-9": "Safety",
}


def check_unique(ids, what, path):
    duplicates = sorted({i for i in ids if ids.count(i) > 1})
    if duplicates:
        raise InvalidResult(f"duplicate {what} IDs in {path}: {', '.join(duplicates)}")


def check_files(folder, expected):
    """Report missing and unexpected JSON files in `folder`; return the expected files that exist."""
    found = {path.name for path in folder.glob("*.json")} if folder.is_dir() else set()
    problems = [f"missing {folder / name}" for name in sorted(set(expected) - found)]
    problems += [f"unexpected file {folder / name}" for name in sorted(found - set(expected))]
    return problems, [folder / name for name in expected if name in found]


def collect(paths, check):
    """Run `check` on each path and return the problems."""
    problems = []
    for path in paths:
        try:
            check(path)
        except InvalidResult as error:
            problems.append(str(error))
    return problems


# Steps. Each returns (problems, number of checked files) and may use `load_valid` for earlier results.

def validate_decisions(results):
    def check(path):
        decisions = load_json(path)
        check_schema(decisions, "decisions.schema.json", path)
        check_unique([d["id"] for d in decisions], "decision", path)
    return collect([results / "decisions.json"], check), 1


def validate_quality_attributes(results):
    def check(path):
        attributes = load_json(path)
        check_schema(attributes, "quality-attributes.schema.json", path)
        check_unique([qa["id"] for qa in attributes], "quality attribute", path)
        check_unique([rf["id"] for qa in attributes for rf in qa["refinements"]], "refinement", path)
        for qa in attributes:
            if qa["name"] != ISO_CHARACTERISTICS[qa["id"]]:
                raise InvalidResult(f"{qa['id']} in {path} must be named {ISO_CHARACTERISTICS[qa['id']]!r}")
            for refinement in qa["refinements"]:
                if not refinement["id"].startswith(f"RF-{number(qa['id'])}."):
                    raise InvalidResult(f"refinement {refinement['id']} of {qa['id']} in {path} has the wrong number")
    return collect([results / "quality_attributes.json"], check), 1


def validate_scenarios(results):
    attributes = load_valid(results, "quality-attributes", "quality_attributes.json")
    problems, paths = check_files(results / "scenarios", [f"{qa['id']}.json" for qa in attributes])
    refinements_by_qa = {qa["id"]: {rf["id"] for rf in qa["refinements"]} for qa in attributes}

    def check(path):
        qa_id = path.stem
        scenarios = load_json(path)
        check_schema(scenarios, "scenarios.schema.json", path)
        check_unique([s["id"] for s in scenarios], "scenario", path)
        for scenario in scenarios:
            if scenario["quality_attribute_id"] != qa_id:
                raise InvalidResult(f"{scenario['id']} in {path} belongs to {scenario['quality_attribute_id']}, not {qa_id}")
            if scenario["refinement_id"] not in refinements_by_qa[qa_id]:
                raise InvalidResult(f"{scenario['id']} in {path} references unknown refinement {scenario['refinement_id']} of {qa_id}")
            if not scenario["id"].startswith(f"S-{number(qa_id)}."):
                raise InvalidResult(f"scenario {scenario['id']} of {qa_id} in {path} has the wrong number")
        uncovered = refinements_by_qa[qa_id] - {s["refinement_id"] for s in scenarios}
        if uncovered:
            raise InvalidResult(f"{path} has no scenario for {', '.join(sorted(uncovered))}")

    return problems + collect(paths, check), len(attributes)


def validate_sensitivity_points(results):
    decisions = load_valid(results, "decisions", "decisions.json")
    load_valid(results, "scenarios", "scenarios/")
    refinements = {
        s["id"]: s["refinement_id"]
        for path in sorted((results / "scenarios").glob("*.json"))
        for s in load_json(path)
    }
    pairs = {f"SP-{number(d['id'])}-{number(s)}.json": (d["id"], s) for d in decisions for s in refinements}
    problems, paths = check_files(results / "raw" / "sensitivity_points", pairs)

    def check(path):
        decision_id, scenario_id = pairs[path.name]
        point = load_json(path)
        check_schema(point, "sensitivity-point.schema.json", path)
        check_sensitivity_point(point, decision_id, refinements, path)
        if point["scenario_id"] != scenario_id:
            raise InvalidResult(f"{path} holds the sensitivity point for {point['scenario_id']}, not {scenario_id}")

    return problems + collect(paths, check), len(pairs)


def validate_risk_assessments(results):
    decision_ids = {d["id"] for d in load_valid(results, "decisions", "decisions.json")}
    candidates = {c["decision_id"]: c for c in load_json(results / "risk_candidates.json")["candidates"]}
    problems, paths = check_files(results / "risk_assessments", [f"{d}.json" for d in candidates])

    def check(path):
        check_risk_assessments(load_json(path), candidates[path.stem], decision_ids, path)

    return problems + collect(paths, check), len(candidates)


VALIDATORS = {
    "decisions": validate_decisions,
    "quality-attributes": validate_quality_attributes,
    "scenarios": validate_scenarios,
    "sensitivity-points": validate_sensitivity_points,
    "risk-assessments": validate_risk_assessments,
}


def load_valid(results, step, file):
    """Load the results of an earlier step, which must be valid."""
    problems, _ = VALIDATORS[step](results)
    if problems:
        raise InvalidResult(f"the results of step {step} are invalid; validate that step first")
    return load_json(results / file) if file.endswith(".json") else None


def check_schemas():
    import jsonschema

    names = sorted(path.name for path in (SKILL_FOLDER / "schemas").glob("*.json"))
    for name in names:
        schema = load_schema(name)
        jsonschema.Draft202012Validator.check_schema(schema)
        for index, example in enumerate(schema.get("examples", [])):
            errors = schema_errors(example, schema)
            if errors:
                fail(f"example {index} in {name} is invalid: {'; '.join(errors)}")
    qa_names = load_schema("quality-attributes.schema.json")["items"]["properties"]["name"]["enum"]
    if qa_names != list(ISO_CHARACTERISTICS.values()):
        fail("the QA names in quality-attributes.schema.json do not match ISO_CHARACTERISTICS")
    print(f"{len(names)} schemas and their examples are valid")


def main():
    if sys.argv[1:] == ["--schemas"]:
        check_schemas()
        return
    if len(sys.argv) != 3 or sys.argv[2] not in VALIDATORS:
        fail(f"usage: python {Path(sys.argv[0]).name} <results-folder> <{'|'.join(VALIDATORS)}>\n"
             f"       python {Path(sys.argv[0]).name} --schemas")
    results, step = Path(sys.argv[1]), sys.argv[2]
    try:
        run_data = load_run(results)
        check_earlier_steps_completed(run_data, step)
        problems, count = VALIDATORS[step](results)
    except InvalidResult as error:
        fail(str(error))
    problems += stale_problems(results, step, run_data)
    if problems:
        record_validation_failure(results, step, len(problems))
        listing = "\n".join(f"  - {problem}" for problem in problems)
        fail(f"{plural(len(problems), 'problem')} in step {step}:\n{listing}")
    record_step(results, step)
    print(f"step {step}: {plural(count, 'expected result file')}, all valid")


def stale_problems(results, step, run_data):
    return [f"outdated {path}: created before an earlier step was completed; regenerate it"
            for path in stale_files(results, step, run_data)]


def plural(count, noun):
    return f"{count} {noun}" if count == 1 else f"{count} {noun}s"


if __name__ == "__main__":
    main()
