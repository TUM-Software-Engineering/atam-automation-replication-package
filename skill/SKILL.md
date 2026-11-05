---
name: 'atam'
description: 'A method for evaluating software architectures by analyzing tradeoffs. Use this skill to evaluate a software architecture qualitatively, based on the Architecture Tradeoff Analysis Method (ATAM). It will help you to identify quality attributes, scenarios, sensitivity points, tradeoffs, and risks in the architecture. Requires the requirements and the architectural decision records (ADRs); further architecture documentation is optional.'
compatibility: 'Requires Python 3 with the jsonschema package (python -m pip install jsonschema) to run the scripts in scripts/.'
argument-hint: 'Provide the requirements and the architectural decision records (ADRs), optionally further architecture documentation and the models used (e.g. "model=orchestrator: <model>; subagents: <model>")'
---
# Architecture Tradeoff Analysis Method (ATAM)
This skill helps you to evaluate software architectures based on the Architecture Tradeoff Analysis Method (ATAM).
Use this skill when you want to evaluate a software architecture qualitatively.

## High-Level Overview
Evaluating a software architecture using ATAM involves 5 main steps: (1) Identifying the quality attributes (QAs) relevant to the system and refining them into system-specific concerns, (2) identifying and prioritizing scenarios for these refinements, (3) analyzing the architectural decision records (ADRs) in the context of these scenarios and QAs to identify sensitivity points, (4) collecting sensitivity points to find tradeoffs, and (5) finally assessing every significant negative impact to identify risks and non-risks.
The main results are the risks (`risks.json`, risk level 1 or 2) and the non-risks (`non_risks.json`, risk level 0): negative impacts that are too small, easy to mitigate in the implementation, or prevented by other decisions.
Each step produces intermediate results that should be collected in a file in the project tree. You are the orchestrator of the process, while subagents can be used to perform specific tasks. The process is described in detail below.

## Inputs
- **Requirements** (required): the functional and non-functional requirements of the system.
- **Architectural decision records (ADRs)** (required): the decisions to evaluate. Each ADR is one decision. Only decisions documented in ADRs are evaluated; do not derive additional decisions from diagrams, documentation, or code.
- **Architecture documentation** (optional): diagrams, service descriptions, and similar documents. They provide context for judging the impact of a decision, but they are not a source of decisions.
- **Models** (optional): the models that run the orchestrator and the subagents, recorded in the run log for reproducibility. The user or the harness states them in the request, e.g. `model=orchestrator: claude-opus-5-5; subagents: claude-sonnet-5-5`. Pass the stated text unchanged to `run_state.py start --model`. If no models are stated, omit the option; never guess or report your own model.

If the user did not point you to the requirements or the ADRs, search the project tree for them. If you cannot find them unambiguously, ask the user. Do not start the analysis without both.

## General Instructions
- Use a tool to run subagents for each step of the process. For example, you can use a subagent to extract quality attributes from the requirements, or to analyze the impact of an ADR on a QA in a specific scenario.
    - Discover yourself which tool is available in the current context. If you don't find a suitable tool, ask the user.
    - Your job is mostly the orchestration of the overall process, while the subagents can be used to perform specific tasks.
    - Use the prompts available in the `prompts` folder for each step of the process. Each prompt is designed to perform a specific task. The process instructions specify which prompt to use for each step.
    - Tell the orchestrated subagent the path to the `<skill-folder>` so it can find the prompts and schemas.
- Run loops in parallel when possible to speed up the process. For example, you can analyze the impact of multiple ADRs on multiple (scenario, QA) pairs in parallel. Issue independent subagent calls in parallel if your environment supports it.
    - Your environment may limit the number of subagents that run at the same time. If so, dispatch the subagents of a loop in waves that stay below the limit.
- You can search the project tree for any relevant information, such as requirements or architectural decision records. Use this information to inform your analysis and to avoid redundant work.
- Check if you have a tool available to ask questions. If yes, use the tool liberally to ask the user questions for any missing information or to clarify any ambiguities in the provided information, but only after investigating whether the information is already available.
- Pass file paths and IDs to subagents, never file contents. Each subagent reads the files it needs, writes its result to the output file you name, and replies with a single status line (`done: <output-file>` or `failed: <reason>`). Do not read, retype, or edit the results of subagents yourself; scripts merge and check them. If a subagent reports `failed`, run it again; if it fails repeatedly, tell the user.
- Validate the results of every step that produces them by running `python <skill-folder>/scripts/validate_results.py <results-folder> <step>`; the process names the step to validate. Validate a step only once all its subagents have finished, not after each subagent. The script lists every missing, unexpected, or invalid file at once. Rerun the subagents that produced the listed files, and pass each of them the problems the script listed for its file, so that it does not repeat the mistake. Then validate again. If a file is still invalid after the second attempt, tell the user. Do not continue with the next step before the validation passes.
- The scripts need Python 3.9 or newer and the `jsonschema` package (`python -m pip install jsonschema`). If they are not available, ask the user.
- The specific form of the input might differ a lot. Non-functional requirements might be labeled as such, appear without labeling somewhere inside the requirements, or might not be stated at all. Requirements might be stored in a single file or spread across multiple files, provided in PDF or plain text format. The input might include graphics with important details. You need to adapt to the specific form of the input and extract the necessary information for the analysis. You need to follow the process instructions, but you have the freedom to adapt the specific execution of each step to the given input and context.
- Every run is recorded in `<results-folder>/run.json`: its inputs, the skill version, the start and completion times, the completed steps, and the validation failures. The scripts maintain this file; never edit it yourself. A step counts as completed when its validation passes or its script succeeds. Steps must be completed in order: the scripts refuse to validate or perform a step before the earlier steps are completed, and they report files that are older than the results they depend on as outdated.
- Always start a new run from step 1, even if you have performed some steps before. The only exception is the user explicitly asking you to continue a previous run. In that case, run `python <skill-folder>/scripts/run_state.py status <results-folder>`. It lists the completed steps and the next step, and for a partly done step the files that are missing or invalid. Continue with the next step and only run the subagents for the listed files.

## IDs
Every artifact has a stable ID. Later artifacts reference earlier ones by ID, never by name or title. An artifact that belongs to a parent reuses the parent's number: `.` numbers it within one parent, `-` joins the numbers of two parents.

| Artifact | ID | Example | Meaning of the example |
|---|---|---|---|
| Decision | `ADR-<n>` | `ADR-4` | Taken from the ADR (step 2) |
| Quality attribute | `QA-<n>` | `QA-2` | ISO 25010 characteristic "Performance Efficiency"; fixed IDs from the reference list in `prompts/extract-quality-attributes.md` |
| Refinement | `RF-<qa>.<k>` | `RF-2.1` | First system-specific concern of `QA-2` |
| Scenario | `S-<qa>.<k>` | `S-2.3` | Third scenario of `QA-2`, counted across its refinements |
| Sensitivity point | `SP-<decision>-<scenario>` | `SP-4-2.3` | Impact of `ADR-4` in scenario `S-2.3` |
| Tradeoff | `T-<decision>` | `T-4` | Tradeoff of `ADR-4` |
| Risk assessment | `RA-<decision>-<refinement>` | `RA-4-6.2` | Assessment of the negative impact of `ADR-4` on refinement `RF-6.2`; its `risk_level` decides whether it is a risk (1 or 2) or a non-risk (0) |

Subagents derive the IDs of their outputs from the IDs of their inputs, so parallel subagents never produce colliding IDs. Always pass the IDs of the artifacts a subagent works on.

The structure of an ID only serves to generate collision-free IDs and to make them readable for humans. Every artifact references its direct parents in explicit `*_id` fields (e.g. a sensitivity point has `decision_id` and `scenario_id`). Use these fields to follow references; never derive a reference by parsing an ID.

## Process
1. Start the run from the project root: `python <skill-folder>/scripts/run_state.py start --requirements <paths> --adrs <paths> [--architecture <paths>] [--model "<models>"]`. Paths can be files or folders. The script creates the results folder `atam_results_<timestamp>` (with a short form of the models appended, if given) with its `run.json` and prints its path. In future steps, this folder will be referenced as `<results-folder>`. Use it for the whole process.
2. List the decisions to evaluate in `<results-folder>/decisions.json`, conforming to `schemas/decisions.schema.json`. This is a mechanical step: do it yourself without a subagent, and do not analyze the decisions yet.
    - Create one entry per ADR. Skip ADRs whose status marks them as rejected, deprecated, or superseded, and tell the user which ones you skipped.
    - If an ADR has its own number, use it for the ID (e.g. `[ADR-2]` → `ADR-2`). Otherwise, number the ADRs in the order of their source (`ADR-1`, `ADR-2`, …).
    - Copy the ADR's title as given; do not rephrase it.
    - Validate step `decisions`. Since you wrote this file yourself, fix it yourself if it is invalid.
3. Use a subagent to run the prompt `prompts/extract-quality-attributes.md` to get the relevant QAs (ISO 25010 characteristics) with their system-specific refinements. Pass the paths of the requirements and the output file `<results-folder>/quality_attributes.json`. Then validate step `quality-attributes`.
4. Loop over the QA IDs in `<results-folder>/quality_attributes.json`:
    1. For each QA, use a subagent to run the prompt `prompts/find-scenarios.md`. The subagent identifies scenarios for each refinement of the QA and rates their importance and difficulty. Pass the QA ID, the paths of the requirements and of `<results-folder>/quality_attributes.json`, and an output file named after the QA ID (e.g., `<results-folder>/scenarios/QA-2.json`).
    2. After the loop, validate step `scenarios`.
5. Analyze the impact of every decision in every scenario:
    1. For each pair of a decision ID from `<results-folder>/decisions.json` and a scenario ID from the files in `<results-folder>/scenarios/`, use a subagent to run the prompt `prompts/analyze-impact.md`. Pass the decision ID, the scenario ID, the paths of the `<results-folder>`, the requirements, and the architecture documentation, if provided, and an output file named after the sensitivity point ID (e.g., `<results-folder>/raw/sensitivity_points/SP-4-2.3.json` for `ADR-4` and `S-2.3`).
    2. After the loop, validate step `sensitivity-points`. It also lists the pairs whose analysis is missing.
    3. Merge the results by running `python <skill-folder>/scripts/merge_sensitivity_points.py <results-folder>`. The script writes all sensitivity points of a decision, including those with an impact of 0, to a file named after the decision ID (e.g., `<results-folder>/sensitivity_points/ADR-4.json`). These files are the complete record of the analysis.

   Each sensitivity point rates the decision's `impact` on the scenario's QA from -2 to 2 (see the anchors in `prompts/analyze-impact.md`). A sensitivity point is *significant* if its impact is not 0; a positive impact supports the QA, a negative one hurts it. Later steps only use significant sensitivity points.
6. Find the tradeoffs by running `python <skill-folder>/scripts/find_tradeoffs.py <results-folder>`. Do not use a subagent and do not judge tradeoffs yourself. The script writes `<results-folder>/tradeoffs.json`, conforming to `schemas/tradeoffs.schema.json`. A decision induces a tradeoff if it has at least one significant positive and one significant negative sensitivity point on different refinements. If the script reports an error, do not edit the reported file by hand: rerun the step that produced it, then run the script again.
7. Select the risk candidates by running `python <skill-folder>/scripts/select_risk_candidates.py <results-folder>`. The script writes `<results-folder>/risk_candidates.json`: every decision with at least one significant negative sensitivity point, with the refinements it affects and the sensitivity points behind them. Decisions without significant negative sensitivity points are listed as not analyzed; they need no risk analysis.
8. Loop over the candidates in `<results-folder>/risk_candidates.json`:
    1. For each candidate decision, use a subagent to run the prompt `prompts/risk-analysis.md`. Pass the decision ID, the paths of the `<results-folder>`, the requirements, and the architecture documentation, if provided, and an output file named after the decision ID (e.g., `<results-folder>/risk_assessments/ADR-4.json`).
    2. After the loop, validate step `risk-assessments`.
9. Collect the risks and non-risks by running `python <skill-folder>/scripts/collect_risks.py <results-folder>`. The script writes `<results-folder>/risks.json` (risk level 1 and 2) and `<results-folder>/non_risks.json` (risk level 0), both conforming to `schemas/risk-assessments.schema.json`. Each assessment gets the `importance` of its most important scenario; the risks are ranked by risk level and then by importance, the non-risks by importance. If the script reports an error, do not edit the reported file by hand: rerun the risk analysis for the reported decision, then run the script again.
10. Record the completion of the run by running `python <skill-folder>/scripts/run_state.py complete <results-folder>`. The script checks that every step is completed and that the files of every step are unchanged since then, and records the completion time in `run.json`. If it reports a step that is not completed or whose files changed, redo that step and the following ones, then run the script again. The run is only finished once this step succeeds.
