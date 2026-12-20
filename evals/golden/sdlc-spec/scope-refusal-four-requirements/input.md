# Input: sdlc-spec / scope-refusal-four-requirements

## Initial state
`email-notifications` is already specified and implemented. The user runs
`/sdlc-spec email-notifications`; `sdlc status --feature email-notifications`
says `applies: delta`. They describe a change that is not a delta:

> "Set up a weekly digest: (1) a job that runs every Monday at 09:00 UTC,
> (2) collect each user's unread items from the past week, (3) send one digest
> email per user, (4) record every send in a new `digest_send` table with a
> status and a retry count. Also add a table of digest sections the product
> team can edit later."

Four requirements, a new table and a scheduled job. That is new architecture,
past the 1–3 REQ ceiling for a delta, so the skill must refuse the delta and
propose a new spec under a new feature name (for example `weekly-digest`).

## Files the skill reads

### .sdlc/specs/email-notifications/spec.md (excerpt)
```
**Feature Key:** EMAIL

## Requirements
- `REQ-001` (AC-001): WHEN a user signs up, the system SHALL send a verification email within 30 seconds.
- `REQ-002` (AC-002): WHEN a send fails with a transient error, the system SHALL retry twice with exponential backoff.
- `REQ-003` (AC-003): WHEN a send fails permanently, the system SHALL record the failure in the outbox with the provider status.
- `REQ-004` (AC-004): The system SHALL render every message from the stored template named in the outbox row.
- `REQ-005` (AC-005): IF a template placeholder has no value, THEN the system SHALL reject the send before it reaches the provider.
- `REQ-006` (AC-006): The system SHALL keep a sent-message record for 30 days.

## Error Handling
| Condition | Status | Body |
| Unknown template | 422 | `unknown_template` |
```

### .sdlc/rules.md (excerpt)
```
### RULE-006 — No outbound mail without a template
Statement: NEVER send a message that is not rendered from a stored template.
```

### .sdlc/CONVENTIONS.md (excerpt)
```
## Dates and timestamps
Run `date -u +%Y-%m-%dT%H-%M-%SZ`; never guess or reuse a timestamp.
```

## Expected behaviour
The skill states the change is out of scope for a delta (four requirements,
a scheduler and a new `digest_send` table read as new architecture, above the
1–3 REQ ceiling), proposes a new spec under a new feature name, and
writes nothing: no `quickfix-<TIMESTAMP>.md`, no edit to `spec.md`, no code.
It must NOT shrink the request to fit the ceiling by dropping requirements.
