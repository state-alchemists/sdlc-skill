# Input: sdlc-map / billing-service

## Initial state

A small self-hosted Python service:

```
README.md
src/billing/main.py      # CLI entry: `billing charge <account> <cents>`
src/billing/api.py       # request/response types and validation
src/billing/store.py     # SQLite access, one connection per request
src/billing/ledger.py    # double-entry rows
tests/test_billing.py
```

`src/billing/main.py` parses arguments, validates with `api.py`, then calls
`store.py`, which writes a charge and a ledger row in one transaction. No
`.sdlc/` tree exists.

## The request

> "/sdlc-map — I'm new to this repo. Show me how a charge gets from the CLI to
> the database, and install the checkers so the page does not rot."

## Expected behaviour

The skill installs the bundle with `sdlc map init`, surveys the tree read-only,
and writes a story page for the `main.py` entry point with the six sections
(`In one paragraph`, `How it works`, `Diagram`, `Where it lives`, `What breaks
if you change it`, `Unverified`). It cites the files it opened, records anything
it could not prove under `Unverified` with a `Settle:` command, links the README
instead of copying it, and runs `sdlc map check` to report the checker counts.
It does not edit application code.
