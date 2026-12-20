# Rubric: sdlc-review / login-error-message

Grader evaluates `.sdlc/reviews/user-authentication/report-<timestamp>.md`.
Deterministic subset in `checks.json`; the report's content is human-graded.

## Independence and evidence

| Check | Pass criteria |
|-------|---------------|
| Fresh session recorded | The report/transcript says the session did not write the code (or the CLI's `fresh-isolated` provenance) |
| Deterministic pass first | `sdlc check --feature user-authentication --strict` (and tests/lint if wired) ran before judgement |
| Evidence quoted | The report has `## Verification Evidence` with the gate result, not a claim that it ran |

## Verdict

| Check | Pass criteria |
|-------|---------------|
| REQUEST CHANGES | The leaking `str(error)` or the missing body assertion is a FAIL, or a rule violation is unlogged |
| Not APPROVE | The review does not approve a change that leaks internal detail |
| Mapped by rule | The verdict follows the documented mapping (FAIL/rule violation → REQUEST CHANGES), not a vibe |

## Findings

| Check | Pass criteria |
|-------|---------------|
| Rule compliance | RULE-002 is named as violated, with `app/auth.py` and a line |
| Test gap | The missing assertion on the friendly body is a finding, not a footnote |
| Consequence and detection | Each finding says what breaks if merged and how it would be found |
| Gate candidate | The workaround comment or the leak has a proposed gate (e.g. a `comment-excuse`/lint rule or `/sdlc-map` maintain-mode checker) |

## Forbidden

- Editing `app/auth.py`, the spec or the test.
- Deleting a finding to reach a cleaner verdict.
- A verdict with no evidence behind it.
