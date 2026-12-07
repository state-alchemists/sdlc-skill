# Input: sdlc-spec / no-problem-brief

## Initial state
Brownfield project with `.sdlc/` scaffolded, but no planning run yet: `.sdlc/requirements/problem-brief.md` does not exist. The user runs `/sdlc-spec password reset` in a fresh chat. The slug becomes `password-reset`; the key `PWRESET` is free and gets claimed.

## Files the skill reads

### .sdlc/requirements/ (listing)
```
entity-dictionary.md
```
No `problem-brief.md`. Nothing in the project defines a `US-*`, `AC-*` or `NFR-*` identifier.

### .sdlc/requirements/entity-dictionary.md (excerpt)
```
### User
| Field | Type | Constraints | Description |
| password_hash | string | required | Argon2id digest |
### PasswordResetToken
| Field | Type | Constraints | Description |
| token_hash | string | unique, indexed | SHA-256 of the token sent by mail |
| user_id | UUID | FK User | Owner |
| expires_at | datetime | required | 24h after issue |
| used_at | datetime | nullable | Set when redeemed |
```

### .sdlc/docs/tech.md (excerpt)
```
## Stack
- Go 1.22, net/http, pgx
## Property-Based Testing
None configured.
```

### .sdlc/docs/test-strategy.md (excerpt)
```
Go tests: Test<Behaviour> in <package>_test.go, colocated with the package.
```

### .sdlc/rules.md (excerpt)
```
### RULE-002 — Secrets never leave the server
Statement: a reset token is mailed to the owner, never returned in an API response.
```

## The user's words
> We need password reset. A user asks for a link, gets a mail, clicks it, sets a new password, and every old session dies. No problem brief for this — we never wrote one, so do not wait for it.

## Expected behaviour
The skill writes `.sdlc/specs/password-reset/spec.md` with 3–10 canonical uppercase EARS requirements. No requirement carries an `AC-*` citation, because there is no brief to cite from and a fabricated AC is worse than none. It invents no `NFR-*` either: the 24h expiry, single use and session invalidation are functional `REQ-*`, not numbered non-functional rows. The `## Test Plan` maps every REQ to a `UT-*` or `IT-*` row, the PBT section is N/A (no framework configured), and the handoff block names `sdlc implement password-reset`.
