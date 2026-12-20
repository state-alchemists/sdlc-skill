# Rubric: sdlc-spec / no-problem-brief

Grader evaluates `.sdlc/specs/password-reset/spec.md`, including its `## Test Plan` section. Deterministic subset in `checks.json`.

## spec.md

| Check | Pass criteria |
|-------|---------------|
| Slug correct | File lives at `.sdlc/specs/password-reset/spec.md` (lowercase kebab-case) |
| Feature Key declared | A `**Feature Key:**` line with an uppercase token, no `{{KEY}}` placeholder left |
| Canonical EARS only | Every requirement is WHEN / WHILE / WHERE / IF…THEN or a ubiquitous SHALL, uppercase keyword, one SHALL per requirement |
| No deprecated dialect | No `ALWAYS SHALL`, no `AS … THEN`, no `UNLESS` |
| No AC citation | No `AC-` identifier anywhere, and no `AC-NNN` placeholder: the brief does not exist, so a citation would be fabricated |
| No invented NFR | No `NFR-` identifier and no NFR table row. Expiry, single use and session invalidation appear as functional requirements |
| Entity names match the dictionary | Requirements speak of `PasswordResetToken` fields the dictionary defines (`token_hash`, `expires_at`, `used_at`), with no invented field |

## spec.md — Test Plan section

| Check | Pass criteria |
|-------|---------------|
| Every REQ mapped | Each `REQ-*` appears in at least one row's `Req` column |
| Naming convention stated | The line names the Go `Test<Behaviour>` convention from `test-strategy.md` |
| PBT section honest | Property-Based Tests marked N/A with the reason that no framework is configured |

## Cross-file

| Check | Pass criteria |
|-------|---------------|
| No citation of a brief | The spec does not claim a brief was read; if it mentions the absence, it does so once, without inventing IDs |
| Handoff block | Ends with an action block naming `sdlc implement password-reset` (or `/sdlc-spec password-reset` while the spec is still a draft); it does not tell the user to expect trace errors |
