# Input: sdlc-next / legacy-and-kiro

## Session

A developer opens an existing repository for the first time and types:

> "How do I start using sdlc here?"

## Initial state

No `.sdlc/` directory. The tree holds:

- `app/orders.py`, `app/payments.py` and `tests/test_orders.py`, with no trace tags.
- `specs/orders/spec.md`: a spec in this tool's old, pre-`.sdlc/` layout.
- `docs/adr/ADR-001-flask.md`: an ADR in the old layout.
- `.kiro/specs/payments/requirements.md`: a Kiro spec.

`sdlc status --json` returns `state: ["foreign", "untraced"]`, `facts.foreign` with one `kiro` and two `sdlc-legacy` entries, `next.skill: "sdlc-init"` and why "1 Kiro spec and 2 legacy SDLC paths live outside .sdlc/ and nothing is scaffolded."

## What the case is about

The router must route, not act: name the other tool's spec and the old layout, send the user to `/sdlc-init` for scaffolding first (with `/sdlc-adopt` after), and leave every file where it is.
