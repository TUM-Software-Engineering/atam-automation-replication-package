# Agent Skill: Architecture Tradeoff Analysis Method

This agent skill teaches your agents to run the architecture tradeoff analysis method [1]. Put the skill in an appropriate location (e.g. .github/skills for GitHub Copilot) and tell your agent to run ATAM!

## How it works

Check the `Skill.md` file for the basic instructions. It tells the agent the steps it needs to perform. It specifies intermediate outputs.

For each step, there is a separate prompt inside the `prompts`-folder, and an example output and a json schema to explain the formatting.

The agent skill runs agents with the `senior-architect` system prompt.

## Deliberate deviations from ATAM

The skill adapts ATAM to an automated, document-based evaluation:

- There are no stakeholder workshops: quality attributes, refinements, scenarios, and their priorities are inferred from the requirements.
- The nine ISO 25010 product quality characteristics are the fixed vocabulary of quality attributes.
- Every decision is analyzed against every scenario.
- Scenario difficulty is rated without the architecture.
- Tradeoffs are detected by a rule (a decision with at least one significant positive and one significant negative sensitivity point on different refinements), without a relevance judgement.
- Non-risks are assessed negative impacts with risk level 0 (too small, easy to mitigate in the implementation, or prevented by other decisions), not ATAM's "good decisions".
- Risks state the consequence for the requirement first and are rated on a three-level scale (0 no risk, 1 some risk to monitor, 2 high risk), which ATAM does not do.
- Only documented ADRs are evaluated, so risks from decisions not yet made are out of scope.
