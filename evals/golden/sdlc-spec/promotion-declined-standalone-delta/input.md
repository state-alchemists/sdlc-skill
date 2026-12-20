# Input: sdlc-spec / promotion-declined-standalone-delta

## Initial state
`report-export` is specified and implemented. One earlier delta is
still **unpromoted**: it sits beside `spec.md` and carries `REQ-005`, an id
`spec.md` does not contain. The user runs `/sdlc-spec report-export`; `sdlc status --feature report-export` says `applies: delta`. They ask for a
second small change and, at the promote step, decline:

> "Cap the date range: reject an export whose range starts more than 12 months
> ago with a 400 and a clear message. And no, don't run promote — leave the
> delta beside the spec until review has looked at it."

So the delta must be created, must stay standalone with its own wording, and
must number its added requirement past the `REQ-005` that only the earlier
unpromoted delta holds.

## Files the skill reads

### .sdlc/specs/report-export/spec.md (excerpt)
```
**Feature Key:** EXPORT

## Requirements
- `REQ-001` (AC-001): WHEN a user requests an export, the system SHALL enqueue a job and return a job identifier.
- `REQ-002` (AC-002): WHEN a job completes, the system SHALL serve the CSV from a signed URL that expires after 24 hours.
- `REQ-003` (AC-003): IF a job fails, THEN the system SHALL email the requesting user the failure reason.
- `REQ-004` (AC-004): The system SHALL cap a single export at 100,000 rows.

## Test Plan
| Test | Req |
|------|-----|
| `UT-001` enqueue_returns_job_id | `REQ-001` |
```

### .sdlc/specs/report-export/quickfix-2026-11-20T09-00-00Z.md (excerpt, unpromoted)
```
**Date**: 2026-11-20
**Feature**: report-export  **Key**: EXPORT
**Promoted**: no — kept standalone

## Requirements Delta
### ADDED
- `REQ-005`: WHEN an export completes, the system SHALL name the file `<slug>_<ISO-date>.csv`.
```

### .sdlc/rules.md (excerpt)
```
### RULE-003 — Client errors carry no internals
Statement: NEVER return a stack trace or SQL fragment in a 4xx response body.
```

### .sdlc/CONVENTIONS.md (excerpt)
```
## Dates and timestamps
Run `date -u +%Y-%m-%dT%H-%M-%SZ`; never guess or reuse a timestamp.
```

## Expected behaviour
The skill confirms a one-requirement change, computes the next free `REQ-*`
across `spec.md` **and** the unpromoted delta — so the new id is `REQ-006`, not
`REQ-005` — writes `.sdlc/specs/report-export/quickfix-<TIMESTAMP>.md` with
`**Promoted**: no`, implements and verifies the change, then honours the
declined promotion: `spec.md` keeps `REQ-001`..`REQ-004` and gains neither
`REQ-006` nor the date-range rule, and no file is archived.
