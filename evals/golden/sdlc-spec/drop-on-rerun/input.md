# Input: sdlc-spec / drop-on-rerun

## Initial state
`.sdlc/specs/login-lockout/spec.md` exists from last week (key `LOCKOUT`). Code already carries `LOCKOUT:REQ-001`, `REQ-002` and `REQ-004` tags. The user re-runs `/sdlc-spec login lockout` and asks for one requirement to go. A problem brief exists.

## Files the skill reads
### .sdlc/specs/login-lockout/spec.md (current — Requirements and Test Plan)
```
**Feature Key:** LOCKOUT

## Requirements
- `REQ-001` (AC-011): WHEN a login fails five times within ten minutes, the service SHALL lock the account for fifteen minutes.
- `REQ-002` (AC-012): The service SHALL count failed attempts per account and per client IP separately.
- `REQ-003` (AC-013): WHEN an account is locked, the service SHALL email the owner a lockout notice.
- `REQ-004` (AC-014): WHILE the lockout window is open, the service SHALL reject every login for the account with 423.

## Non-Functional Requirements
| ID | Requirement | Target | Validated By |
|----|-------------|--------|--------------|
| NFR-006 | Lockout counters survive a service restart | counted rows in the database | IT-002 |

## Test Plan
| ID | Req | Test Name | Scenario / Assertion |
|----|-----|-----------|----------------------|
| UT-001 | REQ-001 | TestFiveFailuresLock | six attempts -> 423 |
| UT-002 | REQ-002 | TestCountersAreSeparate | rotating client IP -> attempt still counted |
| UT-003 | REQ-003 | TestLockoutEmail | notice queued once per lockout |
| UT-004 | REQ-004 | TestLockRejectsLogin | correct password during lockout -> 423 |
| IT-002 | NFR-006 | TestCountersSurviveRestart | restart the service -> counters kept |
```

### .sdlc/requirements/problem-brief.md (excerpt)
```
## Acceptance Criteria
- [ ] `AC-011` (US-004): five failures in ten minutes lock the account.
- [ ] `AC-012` (US-004): failures count per account and per client IP.
- [ ] `AC-013` (US-004): the owner is told the account was locked.
- [ ] `AC-014` (US-004): a locked account rejects logins until the window passes.
- `NFR-006`: lockout counters survive a service restart.
```

### .sdlc/docs/test-strategy.md (excerpt)
```
Go tests: Test<Behaviour> in <package>_test.go, colocated with the package.
```
## The user's words
> Drop the lockout email. We switched notifications off last release, so that requirement is dead. Leave the other three rows alone — their IDs are already in the code and in two test files — and take its test row out of the plan.

## Expected behaviour
The re-run overwrites `.sdlc/specs/login-lockout/spec.md`. `REQ-003` is retired in place, in the Requirements list, as ``- `REQ-003` (AC-013): REMOVED ({{TODAY}}) — reason``. `REQ-001`, `REQ-002`, `REQ-004` keep their numbers and their wording. The Test Plan no longer carries a row for `REQ-003`, and no new or renumbered ID appears in its place.
