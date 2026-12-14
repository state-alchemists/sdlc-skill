---
name: sdlc-tend
description: "Use to tend a codebase garden: re-run map checkers, triage drift, shrink ratchets, and graduate open weeds or review gate candidates into at most one deterministic config opinion, Semgrep rule, or `PLANT`-tested invariant checker per run."
disable-model-invocation: true
user-invocable: true
---
# Skill: sdlc-tend

Read `.sdlc/CONVENTIONS.md` § Map pages & § Weeds (or `sdlc show CONVENTIONS.md`). Works with a code map (`.sdlc/map/MAP.md` + `.sdlc/map/map.json`) **or** standalone with `.sdlc/config.json` + `.sdlc/weeds.json`. If neither `.sdlc/map/map.json` nor `.sdlc/weeds.json` exists, stop and route to `/sdlc-map` (for mapping) or `sdlc config init` (for config-only gardening). Never touch application code. Page edits are Tier-2; editing `.sdlc/map/map.json`, `.sdlc/config.json`, deleting a page, or writing a new checker is Tier-1.

## The Gates

1. **Evidence before edit:** open the cited file/function before editing any page.
2. **Mechanical is yours, judgement is the user's:** fix moved paths, renamed symbols, broken links, and section order (Tier-2); ask before deleting claims, changing invariants, or writing a checker (Tier-1).
3. **Never delete a claim to go green:** move unprovable claims to `Unverified` with a `Settle:` command.
4. **A quiet run is a result:** report checker counts (including zero) and the date.
5. **Do not rewrite the map:** flag pages that outgrew themselves for `/sdlc-map`.
6. **A checker is trusted only after it has failed:** keep `PLANT` in the file and re-verify via `--self-test` — a checker that has never been seen failing may read nothing at all.

## Workflow

1. **Deterministic pass:** run `sdlc weed list` first — the open register is the work queue — and `sdlc check` to spot any `ratchet-improved` / `ratchet-loose` ceilings ready to tighten (`sdlc ratchet update`). If `.sdlc/map/map.json` exists, run `sdlc map check` (plain pass + `--self-test`). Exit `2` is drift in the checker list, not a finding: stop and report. Exit `1` covers real findings and an uncaught plant alike — inspect `== … --self-test` blocks first.
2. **Triage & mechanical fixes (when mapped):** inspect each `MISSING`, `STALE`, `BROKEN`, `UNREACHABLE`, `SHAPE`, `TOO LONG`, or `LINE-NUMBER` finding in the code, apply proved fixes, and re-run step 1 (report before/after counts).
3. **Judgement checks (from code):** diff entry points against `Trails`, verify every bog invariant is still enforced (flag rows still saying `nothing enforces it` after two tends), and verify deadfall is still unimported.
4. **Graduate one weed into a gate, at most (Tier-1 — One per run):** only for a mechanically decidable invariant that is already an open weed in `sdlc weed list` or that `sdlc review` nominated as a `Gate candidate`. Prefer the strongest cheap layer first (enable an opinion in `.sdlc/config.json`, add a project linter/Semgrep rule, or write a custom checker):
   - Write `.sdlc/map/scripts/check_<invariant>.py` (when mapped, registered in `.sdlc/map/map.json` → `checkers`) or `.sdlc/checkers/check_<invariant>.py` (when config-only, registered in `.sdlc/config.json` → `gates.checkers`). Stdlib only, exposes `def violations(root: Path) -> list[str]`, exits `0` clean / `1` on violations.
   - **Plant the violation** in `PLANT` inside the file and expose `--self-test` (writes `PLANT` into a temp dir, asserts `violations()` catches it, cleans up in `finally`).
   - **Prove both directions:** `--self-test` catches `PLANT`, and the plain run on the real tree is clean (zero false positives). When it passes, `sdlc weed close <WEED-NNN>`.
   - When mapped, add the script to `.sdlc/map/map.json` → `checkers`, replace `nothing enforces it` with the script path, and settle the `Unverified` entry.
5. **Finish:** if mapped, run `python3 .sdlc/map/scripts/collect_unknowns.py`. Print a compact summary (`checkers`, `weeds open`, `weeds closed`, `wrote`, `fixed`, `opened`, `unowned`, `needs you`).

## Handoff

End with a Session handoff action block (CONVENTIONS.md § Session handoff when `.sdlc/` exists, else `.sdlc/map/MAP.md` § What comes next; if a gate/checker was written, prioritize wiring `sdlc check --strict` or `sdlc map check` into CI), then stop.
