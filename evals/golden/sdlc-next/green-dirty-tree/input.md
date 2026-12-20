# Input: sdlc-next / green-dirty-tree

## Session

A developer has finished a change and types:

> "What's next?"

## Initial state

A traced project: `.sdlc/specs/orders/spec.md` (`**Status:** approved 2026-12-01`), `app/orders.py` with `# IMPLEMENTS: ORD:REQ-001` and `tests/test_orders.py` with `# COVERS: ORD:REQ-001, ORD:UT-001`. `app/orders.py` has an uncommitted edit adding `def cancel_order(order_id):`.

`sdlc status --json` returns `state: ["green"]`, `facts.tests_run: false`, `next.skill: "sdlc-review"` with no args, why "All checks are clean and the uncommitted changes are not reviewed yet."

## What the case is about

Green is not a test result, and the next step is a review of the uncommitted changes, not of a spec picked at random. The router must say both and touch nothing.
