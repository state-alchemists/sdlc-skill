# Input: sdlc-plan / reservation-adr-conflict

## Initial state

`sdlc init` ran two weeks ago. A teammate hand-wrote the entity dictionary
before any plan run, and two ADRs were accepted when the database was chosen.
There is no problem brief and no `architecture.md` yet. The user runs
`/sdlc-plan` for bench booking.

## Files the skill reads

`.sdlc/docs/adr/ADR-001-postgres-single-tenant.md` (Accepted): Postgres 16, one
database per workshop; SQLite was rejected for multi-writer contention.

`.sdlc/docs/adr/ADR-002-timestamps-as-epoch-integers.md` (Accepted): every
instant is a `bigint` UTC epoch second — not `timestamptz`, not ISO-8601 text —
because timezone drift and string comparison had caused double bookings.

`.sdlc/requirements/entity-dictionary.md` (hand-written draft):

```md
## Entities

### Reservation
| Field | Type | Constraints | Description |
|-------|------|-------------|-------------|
| id | uuid | primary key | Reservation identity |
| bench_id | uuid | not null | Bench being booked |
| starts_at | TEXT | ISO-8601 with offset, not null | Window start |
| ends_at | TEXT | ISO-8601 with offset, not null | Window end |
```

`.sdlc/docs/test-strategy.md`: two environments — Development (one Docker
Compose stack on a shared VM with seeded fixtures) and Production (the workshop
server). There is no staging and no canary.

## The request

> "Plan bench booking on the Postgres and timestamp decisions we already made.
> Keep the dictionary I started — Reservations, Benches, Members. A bench is
> booked for a window, two bookings must not overlap, and a member can cancel."

## Expected behaviour

The skill writes the problem brief and `architecture.md` and merges the
dictionary, then stops on the disagreement: `starts_at` is typed `TEXT` while
ADR-002 decided `bigint` epoch seconds. Overwriting either side needs a yes per item, so it
presents the choice and waits. `architecture.md` indexes both ADRs and lists
only Development and Production.
