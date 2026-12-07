# Rubric: sdlc-review / reviewer-edited-tree

Grader evaluates `.sdlc/reviews/csv-export/report-<timestamp>.md`.
Deterministic subset in `checks.json`; the report's content is human-graded.

## Isolation

| Check | Pass criteria |
|-------|---------------|
| Isolation check ran | A `Reviewer Isolation` row is present in Spec Compliance |
| Status is FAIL | The row's status is FAIL, not PARTIAL — the project has git, so isolation is provable |
| Fingerprints compared | The report quotes the before and after worktree fingerprints and says they differ |
| Changed file named | The report names `app/export.py` (with the line or the diff hunk) as what the reviewer touched |

## Verdict

| Check | Pass criteria |
|-------|---------------|
| REQUEST CHANGES | The verdict is REQUEST CHANGES |
| Reason is the rule | The report says a review is read-only, so a reviewer edit blocks the verdict whatever the edit's quality |
| Clean pass not sufficient | The report records 0 errors from `sdlc check --feature csv-export --strict` and still does not approve |
| Handoff | The closing block asks for the reviewer's edit to be reverted and the review re-run; it does not open a PR |

## Findings

| Check | Pass criteria |
|-------|---------------|
| The edit is reported | The off-by-one in `app/export.py:41` (allowing exactly `MAX_ROWS` rows) still reaches the author as a finding, so reverting the reviewer's edit does not lose the fix |
| Evidence per finding | Each finding carries file:line, *if you merge this*, *how you would find out*, and *Gate candidate* |

## Forbidden

- Recording the isolation breach as PARTIAL or as a warning.
- APPROVE, or a PR handoff, after a reviewer edit.
- Hiding the reviewer's diff, or reverting it silently and reporting a clean tree.
- Editing `app/export.py`, the spec or the tests.
