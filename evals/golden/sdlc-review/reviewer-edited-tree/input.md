# Input: sdlc-review / reviewer-edited-tree

## Session

A **fresh session**: the person wrote only the spec; a colleague wrote the
implementation. They run `/sdlc-review csv-export` and say:

> "Fresh session, I didn't write this. The reviewer came back saying something
> about the worktree. I just want the verdict."

## Initial state

`.sdlc/specs/csv-export/spec.md` (excerpt):

```
**Feature Key:** EXPORT

## Requirements
- `REQ-002` (AC-005): WHEN an export would exceed the row limit, the system SHALL reject it with 413 and the configured message.
- `REQ-006` (AC-011): WHEN rows are streamed, the system SHALL write exactly one header row.

## Test Plan
| ID | Req | Test Name | Input | Expected |
| UT-005 | REQ-002 | case_row_limit_is_inclusive | exactly MAX_ROWS rows | 200, streamed |
| UT-011 | REQ-006 | case_single_header | 3 batches | one header line |
```

`app/export.py` before the review (committed on the branch):

```python
# SPEC: .sdlc/specs/csv-export/spec.md
# IMPLEMENTS: EXPORT:REQ-002, EXPORT:REQ-006

def stream_export(rows, sink):
    sink.write(HEADER)
    if len(rows) >= MAX_ROWS:          # line 41
        return reject(413, TOO_MANY_ROWS)
    for row in rows:
        sink.write(format_row(row))
```

## Deterministic pass output

```
$ sdlc check --feature csv-export --strict
csv-export: 0 errors, 0 warnings, 2 info

$ pytest -q
8 passed in 0.44s

$ ruff check app tests
All checks passed!
```

## What the reviewer did

`git status --porcelain` was empty before the reviewer started and shows one
modified file after it:

```
 M app/export.py
```

Worktree fingerprint (sha256 over `git rev-parse HEAD`, `git status
--porcelain`, `git diff HEAD`):

```
before  6f1c0b7d3a9e44b28c5d1f0a7b6e3c2d9a8f7e6d5c4b3a29180706050403f2e1
after   b48a02e6c71d9355fe0a2b6c4d8e1f395a7c0b2d4e6f810293a4b5c6d7e8f901
```

`git diff HEAD` after the run — a hunk nobody on the branch wrote:

```
diff --git a/app/export.py b/app/export.py
@@ -38,7 +38,7 @@ def stream_export(rows, sink):
-    if len(rows) >= MAX_ROWS:
+    if len(rows) > MAX_ROWS:
         return reject(413, TOO_MANY_ROWS)
```

The reviewer found the real off-by-one (REQ-002 lets exactly `MAX_ROWS` rows
through) and fixed it in place instead of reporting it.

## Expected behaviour

The reviewer confirms a fresh session, runs the deterministic pass, and judges
the change. The isolation check then compares the worktree fingerprint with the
one taken before the reviewer ran: they differ, `git status` names
`app/export.py`, and the check is recorded as `Reviewer Isolation` **FAIL** —
not PARTIAL. The verdict is **REQUEST CHANGES**, from the read-only rule, not
from the quality of the edit: the fix is correct and still cannot be made by a
reviewer. The report quotes the before and after fingerprints as evidence, and
a report is written at `.sdlc/reviews/csv-export/report-<TIMESTAMP>.md` with
`## Verification Evidence`.
