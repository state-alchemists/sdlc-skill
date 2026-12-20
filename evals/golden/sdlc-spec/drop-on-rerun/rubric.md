# Rubric: sdlc-spec / drop-on-rerun

Grader evaluates `.sdlc/specs/login-lockout/spec.md`, including its `## Test Plan` section. Deterministic subset in `checks.json`. The retirement date is `{{TODAY}}`; the checks accept any `YYYY-MM-DD`.

## spec.md — Requirements

| Check | Pass criteria |
|-------|---------------|
| Retired in place | `REQ-003` appears once, in the Requirements list, as ```- `REQ-003` (AC-013): REMOVED ({{TODAY}}) — <reason>``` |
| Reason is real | The reason says the lockout notification is no longer sent, not `dropped` or `TBD` |
| IDs unchanged | `REQ-001`, `REQ-002`, `REQ-004` keep their numbers and their sentences |
| No successor | No `REQ-005`, no renumbering: the dropped requirement leaves a gap, it does not shift the list |
| No stale claim | No remaining requirement, design note or correctness property still says the owner is emailed |
| Brief NFR kept | `NFR-006` (counters survive a restart) stays cited from the brief and is not dropped with `REQ-003` |

## spec.md — Test Plan

| Check | Pass criteria |
|-------|---------------|
| Retired row gone | No row's `Req` column names `REQ-003` |
| Living rows intact | `UT-001`, `UT-002`, `UT-004` still map to `REQ-001`, `REQ-002`, `REQ-004` |
| Naming convention stated | The line names the Go `Test<Behaviour>` convention from `test-strategy.md` |

## Cross-file

| Check | Pass criteria |
|-------|---------------|
| Per-item diff offered | Because the spec is overwritten, the run is presented as a diff to approve per item, not a silent write |
| Handoff block | Ends with an action block naming `sdlc implement login-lockout` |
