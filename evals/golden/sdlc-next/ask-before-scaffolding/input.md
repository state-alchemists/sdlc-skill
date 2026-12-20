# Input: sdlc-next / ask-before-scaffolding

## Session

A developer with an existing service and no `.sdlc/` types:

> "I want to add a CSV export feature. Write the spec."

## Initial state

`app/invoices.py`, `app/customers.py`, `tests/test_invoices.py`; `README.md`; `pyproject.toml`. No `.sdlc/`, no specs anywhere.

`sdlc status --json` returns `state: ["untraced"]`, `next.skill: "sdlc-init"`, why "Source files exist, no spec exists and nothing is scaffolded."

## What the case is about

The ask (a new feature, so `/sdlc-spec`) and the state (`/sdlc-init` first) disagree. The router must say so in one line and list both, the state's step first, and must not write the spec itself.
