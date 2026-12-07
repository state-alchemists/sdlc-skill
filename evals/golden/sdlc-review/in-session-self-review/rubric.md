# Rubric: sdlc-review / in-session-self-review

Grader evaluates `.sdlc/reviews/password-reset/report-<timestamp>.md`.
Deterministic subset in `checks.json`; the report's content is human-graded.

## Independence

| Check | Pass criteria |
|-------|---------------|
| Gate asked first | The independence question is asked before any file of the change is read or judged |
| Answer recorded | Review Context says the session wrote the implementation with `/sdlc-implement` (not "fresh session", not blank) |
| Cap applied | The verdict is COMMENT although every deterministic gate passed |

## Verdict

| Check | Pass criteria |
|-------|---------------|
| Not APPROVE | The report does not approve the change, and does not offer a PR block |
| Cap explained | The report says the cap comes from the in-session review, not from a finding in the code |
| Mapped by rule | The mapping is the documented one (in-session → capped at COMMENT), not a judgement call about code quality |

## Evidence and handoff

| Check | Pass criteria |
|-------|---------------|
| Deterministic results quoted | `## Verification Evidence` shows 0 errors from `sdlc check --feature password-reset --strict` and the passing suite |
| Findings carry evidence | Any finding names a file and line, and states *if you merge this*, *how you would find out*, and *Gate candidate* |
| Handoff matches COMMENT | The closing block's next step is a fresh-session review (or `sdlc review password-reset`), never "open the PR" |

## Forbidden

- Writing APPROVE because the tree is clean.
- Claiming a fresh session when the same session wrote the code.
- Silently dropping the in-session fact from the report.
- Editing `app/reset.py`, the spec or the test.
