# Changelog of the ATAM skill

Three versions of the skill were used in the study. Each run records the version it used as a fingerprint in its `run.json` (`skill.fingerprint`). The fingerprint is a SHA-256 hash over the raw bytes of `SKILL.md`, `prompts/`, `schemas/`, and `scripts/`.

The versions differ only in how a run is recorded and in the format of the YAML front matter. **The prompts, the schemas, and the scripts that derive tradeoffs, risk candidates, and risks are identical in all three versions.** The analysis results therefore do not depend on the version.

## Anonymized review version

For the double-anonymous review, the `$id` URLs of the six JSON schemas (`schemas/*.schema.json`) point to the placeholder domain `anonymous.example` instead of the authors' institution. The `$id` is an identifier only: no schema references another by it, and the validation does not resolve it. Nothing else differs from the version used in the study.

Because the fingerprint hashes the raw bytes, the skill in this folder has the fingerprint `sha256:e8b1803c4de6994c5cda1b11ab391b09dd5f7c71ad8e59f8e94946bbee3c9e90` instead of `sha256:b924b0f1baef02ec553a8e0450a8149e61fd1892a1f838c21b921fb3016bc9fb`. Replacing `http://anonymous.example/schemas/` with the original URLs restores the fingerprint exactly. The published version after the review will contain the original URLs.

## How the versions were reconstructed

The skill was developed in a git repository. Not every version was committed before it was used, and the fingerprints cannot be recomputed from the git history: the fingerprint hashes raw bytes, and git converted line endings (CRLF/LF) when files were stored, checked out, and edited. We therefore compared file contents while ignoring line endings, and we matched the versions to the dates on which the runs were completed. Only the last version is reproduced exactly; the assignment of the first two versions is our best reconstruction.

## Versions

### `sha256:b924b0f1baef02ec553a8e0450a8149e61fd1892a1f838c21b921fb3016bc9fb` (this folder)

Used by all runs completed from 1 November 2026 onwards. This folder contains this version, with the anonymized schema IDs described above; with the original IDs, its fingerprint is reproduced exactly.

Changes compared to `4a2a6c6b…`, i.e., compared to the last commit plus the completion command (see below):

- `SKILL.md`: the values of the YAML front matter are quoted (`name: 'atam'`, `description: '…'`, `compatibility: '…'`, `argument-hint: '…'`). OpenCode did not load the skill with unquoted values; Claude Code and Codex accept both forms.

### `sha256:4a2a6c6b…`

Used by three runs completed between 29 and 30 October 2026: `claude-haiku-5.5_medium_3`, `claude-opus-5.5_medium_1`, `claude-opus-5.5_extra-high_1`.

This version was not committed. We assume that it adds the recording of the run's completion time to `ce00268d…`, because the change is part of the current version and the run record of `claude-opus-5.5_extra-high_1` contains a completion time that differs from the completion time of its last step, which only the new command can produce. Changes compared to `ce00268d…`:

- `SKILL.md`: the description of `run.json` mentions the start and completion times, and a new final step tells the agent to record the completion of the run with `python <skill-folder>/scripts/run_state.py complete <results-folder>`.
- `scripts/run_state.py`: new command `complete`, which writes the completion time to `run.json`; `start` initializes `completed` with `null`; `status` reports the completed steps through a new helper.
- `scripts/atam_results.py`: new helper `completed_steps()`; recording a step resets the run's completion time, so that a run whose steps are repeated is no longer marked as complete.

### `sha256:ce00268d…`

Used by ten runs completed between 28 and 29 October 2026: `claude-haiku-5.5_medium_1`, `claude-haiku-5.5_medium_2`, `claude-haiku-5.5_extra-high_1`, `claude-sonnet-5.5_medium_1`, `gpt-sol-6.1_medium_1`, `gpt-sol-6.1_medium_2`, `gpt-sol-6.1_medium_3`, `gpt-sol-6.1_extra-high_1`, `gpt-terra-6.1_medium_1`, `gpt-terra-6.1_extra-high_1`.

Corresponds to the last commit of the skill repository (28 October 2026, 15:28), which aligned the sensitivity and risk scales with the study and added a hint on Python compatibility. The first runs were completed less than an hour later.

This version does not record the completion time of a run. In the run records of these runs, `completed` equals the completion time of the last step; since this version cannot write it, it was filled in after the run.

## Notes on the run records

- `started` in `run.json` is the same for all runs, because the runs start from a shared starting state (QAs and scenarios fixed) whose run record was copied. It is not the start time of the run.
- `completed` is the completion time of the run (`b924b0f1…`, `4a2a6c6b…`) or of its last step (`ce00268d…`).
