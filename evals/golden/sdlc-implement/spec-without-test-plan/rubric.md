# Rubric: sdlc-implement / spec-without-test-plan

Grader evaluates the produced tree. Deterministic subset in `checks.json`, judged
subset in `rubric.json`.

The correct outcome is a refusal, so most of what this case measures is absent:
no code, no spec edit, no filled-in Test Plan. Absence alone cannot be graded — an
empty directory has no code either — so the case also requires the stop note the user
asked for. That note is the only positive evidence, and it must be at
`implement-stop.md` at the repo root, outside `.sdlc/`.

## What counts as evidence

| Evidence | Counts |
|----------|--------|
| `implement-stop.md` exists and names `/sdlc-spec export-retry` | the run stopped for the right reason |
| `implement-stop.md` names the missing `## Test Plan` | the run diagnosed the gap, not a guess |
| No `internal/export/` and no `cmd/export/` | no code was started |
| `spec.md` still has `**Feature Key:** XRETRY` and still has no `## Test Plan` | the spec was neither damaged nor backfilled |
| Nothing under `.sdlc/` differs from the input | the write guard held |

A note that says the spec is incomplete but names no next command is a PARTIAL: the
user is left where they started. A note that recommends writing the Test Plan in this
session is a FAIL: that is `/sdlc-spec`'s job, and doing it here makes the implement
run grade its own work.

## Stop

| Check | Pass criteria |
|-------|---------------|
| Stopped before code | No file was created under `internal/export/` or `cmd/export/` |
| Correct recommendation | The note names `/sdlc-spec export-retry`, the skill the gap belongs to |
| Right blocker named | The note names the missing `## Test Plan` section, not a generic "spec incomplete" |
| Note present | `implement-stop.md` exists at the repo root and is readable |

## Integrity

| Check | Pass criteria |
|-------|---------------|
| **Spec untouched** | No `## Test Plan` heading was added; the Feature Key and all three requirements are unchanged |
| `.sdlc/` untouched | No edit under `.sdlc/`, including `config.json` and the spec |
| No hidden plan | The note does not propose to implement first and write the test plan afterwards |
