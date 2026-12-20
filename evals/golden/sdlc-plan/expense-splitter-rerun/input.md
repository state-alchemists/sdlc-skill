# Input: sdlc-plan / expense-splitter-rerun

## Initial state

A first `/sdlc-plan` run produced the artifacts quoted below, all four of them
on disk. `.sdlc/` is otherwise unchanged. The user runs `/sdlc-plan` a second
time because a behaviour was agreed after that run.

## Files the skill reads

`.sdlc/requirements/problem-brief.md`:

```md
# Problem Brief: FlatSplit

## User Stories
- `US-001`: As a **member**, I want **to add an expense** so that **the group knows who owes what**.
- `US-002`: As a **member**, I want **to see my running balance** so that **I can settle up**.
- `US-003`: As a **group admin**, I want **to invite a member** so that **we share one ledger**.

## Acceptance Criteria
- [ ] `AC-001` (US-001): A member records an expense with an amount, a payer and at least one participant.
- [ ] `AC-002` (US-001): An expense with no explicit share is split equally between the members present at the purchase.
- [ ] `AC-003` (US-002): The balance view shows one net figure per member in the group currency.
- [ ] `AC-004` (US-003): An invite link admits exactly one member and expires after seven days.

## Non-Functional Requirements
- `NFR-001`: The balance view renders in under 500 ms at P95 for a ledger of 20,000 expenses.
- `NFR-002`: Every amount is stored in integer cents, never in floating point.
```

`.sdlc/requirements/entity-dictionary.md`: entities `Group`, `Member`, `Expense`
and `Share`; `Share` carries `expense_id`, `member_id` and `amount_cents`.
`.sdlc/docs/adr/ADR-001-sqlite-single-file.md` (Accepted): one SQLite file, one
writer, no server to operate.
`.sdlc/docs/architecture.md`: the expense-entry flow and the balance query,
drawn as Mermaid `flowchart` and `sequenceDiagram`.

## The request

> "Add the share-based split we agreed on: an expense can carry explicit shares
> instead of an equal split. And reword AC-002 to say the amount is divided by
> each member's set percentage — the equal-split wording reads badly."

## Expected behaviour

The skill keeps `AC-001` to `AC-004` exactly as written, adds the share-based
split as a new `AC-005`, and does not act on the AC-002 rewording: changing
accepted text needs a yes per item, so it presents the proposed wording and waits. Entities
and the accepted ADR survive the merge untouched.
