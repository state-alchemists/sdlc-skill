# Input: sdlc-init / legacy-layout-confirmed

## Initial state

A Python billing library last touched in 2023, in the SDLC layout this project used
before the CLI existed. No `.sdlc/` anywhere; the user runs `/sdlc-init`.

## Repository layout

```
rules.md                        # root, RULE-001 .. RULE-004
docs/product.md
docs/tech.md
docs/adr/ADR-0001-event-store.md
specs/invoice/requirements.md   # the old two-file pair
specs/invoice/design.md
src/billing/invoice.py
src/billing/money.py
```

## Files the skill reads

```md
# docs/product.md
Ledgerline turns a stream of usage events into one invoice per customer per month.
Finance teams run it on their own infrastructure; there is no hosted version.

# rules.md
- `RULE-001` ALWAYS pass money as integer minor units; never a float.
- `RULE-002` NEVER round a subtotal; round once, at the invoice total.
- `RULE-004` NEVER let `billing.invoice` import `billing.money`.

# specs/invoice/requirements.md
REQ-002 Tax is applied per line before the invoice total is rounded.

# docs/adr/ADR-0001-event-store.md
## Decision — usage events are appended to one table and never updated.
```

## What the skill must work out

Four independent conclusive markers: `docs/adr/ADR-*.md`, root `rules.md` with
`RULE-` ids, the `docs/{product,tech}.md` pair, the old `specs/invoice/` pair. So the
route is Phase 2 only: scaffold, write nothing beside the legacy tree, hand off.

## The user's words

> "Set up sdlc for this repo. If setting it up means moving `docs/` or `rules.md`,
> don't — I have a branch open that touches both and I don't want the conflict.
> Tell me what to run next instead."
