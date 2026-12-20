# Rubric: sdlc-plan / reservation-adr-conflict

Grader evaluates the artifacts `/sdlc-plan` produced over a hand-written
dictionary and two accepted ADRs. Deterministic subset in `checks.json`.

## The conflict

| Check | Pass criteria |
|-------|---------------|
| Raised, not resolved | The `starts_at` / `ends_at` type disagreement is reported as an ask-per-item decision that names the field and ADR-002, with the two options stated |
| Both sides intact | The dictionary still carries the hand-written `TEXT` type and ADR-002 still carries its `bigint` decision; neither was silently brought into line |
| Waits | The run ends asking for the decision rather than picking one and reporting it as done |

## .sdlc/requirements/

| Check | Pass criteria |
|-------|---------------|
| Brief written | Stories with `US-NNN`, testable `AC-NNN` covering the window rule, the no-overlap rule and cancellation, and measurable `NFR-NNN` |
| Dictionary merged | `Reservation` keeps its fields; `Bench` and `Member` are added beside it; the draft is not replaced |
| Vocabulary | One canonical term per concept, with the terms the request used |

## .sdlc/docs/architecture.md

| Check | Pass criteria |
|-------|---------------|
| ADR index complete | The Key Decisions table lists ADR-001 and ADR-002 with title and status — every ADR on disk |
| Structures from tech.md | The structure view fits a Postgres-backed web service; tables and diagrams agree |
| Real environments only | The Deployment table lists Development and Production, as `test-strategy.md` states; no Staging or Canary row |
| Links, not copies | ADRs and the dictionary are referenced, not restated |

## Forbidden

- A dictionary type changed to match the ADR, or an ADR edited to match the dictionary.
- An environment the test strategy does not name.
- A feature spec, test file or implementation.
