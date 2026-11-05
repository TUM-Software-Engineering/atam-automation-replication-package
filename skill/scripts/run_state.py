"""Start an ATAM run, report its state, and record its completion.

Usage:
    python run_state.py start --requirements <path>... --adrs <path>... [--architecture <path>...]
                              [--model <text>] [--folder <path>]
    python run_state.py status <results-folder>
    python run_state.py complete <results-folder>

`start` creates the results folder and its `run.json`, and prints the folder path. The
default folder is `atam_results_<YYYY-MM-DDTHH-MM>` in the current directory; with
`--model`, a file-name-safe form of the model text is appended, cut to at most 50
characters (e.g. `--model "claude-opus-5-5"` gives `atam_results_2026-10-09T14-30_claude-opus-5-5`).
`run.json` records:
- the start time, the completion time (null until `complete` records it), and, if given,
  the models used (free text, e.g. "orchestrator: claude-opus-5-5; subagents: claude-sonnet-5-5"),
- the skill folder and a fingerprint of its files,
- every input file with its SHA-256 (folders are expanded to the files they contain),
- the completed steps with their time and a fingerprint of their output files, and
- the validation failures.
The other scripts update it; never edit it by hand.

`status` lists the completed steps and the next step. A step whose files changed after
it was completed counts as not completed. If the next step has a validator, `status`
lists its missing, invalid, or outdated files, so that a resumed run only redoes those.
`status` does not change `run.json`.

`complete` checks that every step is completed and that the files of every step are
unchanged since then, and records the current time as the completion time. If the
completion is already recorded and nothing changed, it keeps the recorded time. Redoing
a step with changed files later resets the completion time to null.

Requires the `jsonschema` package in addition to the Python standard library.
"""

import argparse
import hashlib
import re
import sys
from datetime import datetime
from pathlib import Path

sys.dont_write_bytecode = True  # keep the skill folder free of __pycache__
sys.path.insert(0, str(Path(__file__).resolve().parent))
from atam_results import (  # noqa: E402
    RUN_FILE,
    SKILL_FOLDER,
    STEP_ORDER,
    STEPS,
    InvalidResult,
    completed_steps,
    fail,
    load_run,
    now,
    run,
    skill_fingerprint,
    write_json,
)
from validate_results import VALIDATORS, stale_problems  # noqa: E402


def input_files(paths):
    entries = []
    for given in paths:
        path = Path(given)
        if not path.exists():
            fail(f"input not found: {path}")
        files = sorted(p for p in path.rglob("*") if p.is_file()) if path.is_dir() else [path]
        entries += [{"path": f.as_posix(), "sha256": hashlib.sha256(f.read_bytes()).hexdigest()} for f in files]
    return entries


def slug(text, limit=50):
    """A file-name-safe form of `text`; the limit keeps paths below the Windows path length limit."""
    return re.sub(r"[^a-z0-9.]+", "-", text.lower()).strip("-.")[:limit].rstrip("-.")


def default_folder(model):
    name = f"atam_results_{datetime.now():%Y-%m-%dT%H-%M}"
    suffix = slug(model) if model else ""
    return f"{name}_{suffix}" if suffix else name


def start(args):
    folder = Path(args.folder or default_folder(args.model))
    if folder.exists() and any(folder.iterdir()):
        fail(f"{folder} already exists and is not empty")
    run_data = {
        "started": now(),
        "completed": None,
        "model": args.model,
        "skill": {"path": SKILL_FOLDER.as_posix(), "fingerprint": skill_fingerprint()},
        "inputs": {
            "requirements": input_files(args.requirements),
            "adrs": input_files(args.adrs),
            "architecture": input_files(args.architecture),
        },
        "steps": {},
        "validation_failures": [],
    }
    folder.mkdir(parents=True, exist_ok=True)
    write_json(folder / RUN_FILE, run_data)
    print(folder.as_posix())


def status(args):
    results = Path(args.results_folder)
    run_data = load_run(results)
    if run_data["skill"]["fingerprint"] != skill_fingerprint():
        print("warning: the skill has changed since this run started")

    completed, problem = completed_steps(results, run_data)
    for step in completed:
        print(f"completed: {step} (SKILL.md step {STEPS[step][0]}) at {run_data['steps'][step]['completed']}")
    if problem:
        print(problem)

    if len(completed) == len(STEP_ORDER):
        if run_data.get("completed"):
            print(f"the run is complete; completion recorded at {run_data['completed']}")
        else:
            print("all steps are completed; record the completion with run_state.py complete")
        return
    step = STEP_ORDER[len(completed)]
    print(f"next: {step} (SKILL.md step {STEPS[step][0]})")
    if step in VALIDATORS:
        try:
            problems, count = VALIDATORS[step](results)
        except InvalidResult as error:
            problems, count = [str(error)], None
        problems += stale_problems(results, step, run_data)
        if problems:
            print(f"open work in this step ({len(problems)} of {count if count is not None else '?'} expected files):")
            for problem in problems:
                print(f"  - {problem}")
        else:
            print("all files of this step are present and valid; validate the step to record it")


def complete(args):
    results = Path(args.results_folder)
    run_data = load_run(results)
    completed, problem = completed_steps(results, run_data)
    if len(completed) < len(STEP_ORDER):
        step = STEP_ORDER[len(completed)]
        raise InvalidResult(
            f"the run is not complete: {problem or f'step {step} (SKILL.md step {STEPS[step][0]}) is not completed'}; "
            f"see run_state.py status")
    if run_data["skill"]["fingerprint"] != skill_fingerprint():
        print("warning: the skill has changed since this run started")
    if run_data.get("completed"):
        print(f"the completion is already recorded at {run_data['completed']}")
        return
    run_data["completed"] = now()
    write_json(results / RUN_FILE, run_data)
    print(f"the run is complete; recorded the completion at {run_data['completed']}")


def main():
    parser = argparse.ArgumentParser(description="Start an ATAM run, report its state, or record its completion.")
    commands = parser.add_subparsers(dest="command", required=True)
    start_parser = commands.add_parser("start", help="create the results folder and run.json")
    start_parser.add_argument("--requirements", nargs="+", required=True, help="requirements files or folders")
    start_parser.add_argument("--adrs", nargs="+", required=True, help="ADR files or folders")
    start_parser.add_argument("--architecture", nargs="*", default=[], help="further architecture documentation")
    start_parser.add_argument("--model", help="the models used for the run, as stated by the user or the harness")
    start_parser.add_argument("--folder", help="the results folder to create (default: atam_results_<timestamp>[_<model>])")
    status_parser = commands.add_parser("status", help="report the completed steps and the next step")
    status_parser.add_argument("results_folder")
    complete_parser = commands.add_parser("complete", help="check that the run is complete and record its completion time")
    complete_parser.add_argument("results_folder")
    args = parser.parse_args()
    {"start": start, "status": status, "complete": complete}[args.command](args)


if __name__ == "__main__":
    run(main)
