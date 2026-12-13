---
name: sdlc-tend
description: "Use when a code map already exists and the code has moved since the last pass. Runs `sdlc map check` (both passes), fixes only what the code proves, and optionally writes at most one `PLANT`-tested invariant checker per run."
disable-model-invocation: true
user-invocable: true
---
# Skill: sdlc-tend

Read `.sdlc/CONVENTIONS.md` § Map pages (if `.sdlc/` exists), `.sdlc/map/MAP.md`, and `.sdlc/map/map.json`. Either file missing? Stop and route to `/sdlc-map` — this skill tends a map and never installs one. Never touch application code. Page edits are Tier-2; editing `.sdlc/map/map.json`, deleting a page, or writing a new checker is Tier-1.

## The Gates

1. **Evidence before edit:** open the cited file/function before editing any page.
2. **Mechanical is yours, judgement is the user's:** fix moved paths, renamed symbols, broken links, and section order (Tier-2); ask before deleting claims, changing invariants, or writing a checker (Tier-1).
3. **Never delete a claim to go green:** move unprovable claims to `Unverified` with a `Settle:` command.
4. **A quiet run is a result:** report checker counts (including zero) and the date.
5. **Do not rewrite the map:** flag pages that outgrew themselves for `/sdlc-map`.
6. **A checker is trusted only after it has failed:** keep `PLANT` in the file and re-verify via `--self-test` — a checker that has never been seen failing may read nothing at all.

## Workflow

1. **Deterministic pass:** run `sdlc weed list` first — the open register is the work queue. Then run `sdlc map check` (it runs both the plain pass and `--self-test`). Exit `2` is drift in the checker list, not a finding: stop and report. Exit `1` covers real findings and a plant the self-test failed to catch alike, so read the `== … --self-test` blocks — stop and report if any plant went uncaught, and continue only when the failures are findings.
2. **Triage & mechanical fixes:** inspect each `MISSING`, `STALE`, `BROKEN`, `UNREACHABLE`, `SHAPE`, `TOO LONG`, or `LINE-NUMBER` finding in the code, apply proved fixes, and re-run step 1 (report before/after counts).
3. **Judgement checks (from code):** diff entry points against `Trails`, verify every bog invariant is still enforced (flag rows still saying `nothing enforces it` after two tends), and verify deadfall is still unimported.
4. **Write one checker, at most (Tier-1 — One per run):** only for a mechanically decidable bog invariant that is already an open weed in `sdlc weed list` — the register holds the date — or that `sdlc review` nominated as a `Gate candidate`. Neither? Write no checker this run.
   - Write `.sdlc/map/scripts/check_<invariant>.py` (stdlib only, reads `map_config`, exposes `def violations(root: Path) -> list[str]`, exits `0` clean / `1` on violations).
   - **Plant the violation** in `PLANT` inside the file and expose `--self-test` (writes `PLANT` into a temp dir under `map_config.ROOT`, asserts `violations()` catches it, cleans up in `finally`).
   - **Prove both directions:** `--self-test` catches `PLANT`, and the plain run on the real tree is clean (zero false positives). When it passes, `sdlc weed close <WEED-NNN>` the weed it gates.
   - Add the script to `.sdlc/map/map.json` → `checkers`, replace `nothing enforces it` with the script path, and settle the `Unverified` entry.
5. **Finish:** run `python3 .sdlc/map/scripts/collect_unknowns.py` and print a compact summary (`checkers`, `weeds open`, `weeds closed`, `wrote`, `fixed`, `opened`, `unowned`, `needs you`).

## Handoff

End with a Session handoff action block (CONVENTIONS.md § Session handoff when `.sdlc/` exists, else `.sdlc/map/MAP.md` § What comes next; if a checker was written, prioritize wiring `sdlc map check` into CI), then stop.
