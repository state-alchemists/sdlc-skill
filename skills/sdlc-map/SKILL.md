---
name: sdlc-map
description: Map an unfamiliar codebase (one page per system, one story per entry point) and install four deterministic drift checkers. Never writes a page for an unopened hop.
disable-model-invocation: true
user-invocable: true
---
# Skill: sdlc-map

Read `.sdlc/CONVENTIONS.md` § Map pages (if `.sdlc/` exists) and `assets/MAP.md`. Never edit application code. Link existing `ARCHITECTURE.md` / ADRs instead of restating decisions.

## The Four Gates

1. **Which arrival?** Ask before writing: *new joiner* (reading order), *on call* (symptom lookup), *changing a file* (one trail), or *deciding what to change* (map + deadfall). One page per arrival is usually enough.
2. **No page from an unopened hop.** Only record hops whose file and function you actually opened; label anything unreachable `Unverified` with the command that settles it.
3. **Discovery before documentation.** Survey read-only first; keep unmapped systems in a "not yet mapped" table.
4. **Checkers last, and failures are findings.** Never delete a claim to make a checker pass.

## Workflow

1. **Survey (read-only):** enumerate entry points (CLIs, routes, jobs, hooks), top two tree levels, existing enforcement (linters, types, tests), build/ship, and existing docs.
2. **Confirm target:** ask the arrival question and pick at most one entry point (<= 3 choices).
3. **Install (Tier-1, never overwrite existing files):** copy `assets/scripts/` → `scripts/`, `assets/map.json` → `map.json`, `assets/MAP.md` → `MAP.md`, and `assets/templates/*.md` beside the pages folder (`_docs/` default). Configure `pages`, `unknowns`, `tiers`, and `repositories` in `map.json`; add one line pointing at `MAP.md` if `AGENTS.md` exists.
4. **Walk one trail:** trace the chosen entry point hop by hop into a story page (`assets/templates/story-page.md`).
5. **Draw map page (`assets/templates/map-page.md`):** **Shape**, **Seams**, **Trails**, **The bog** (invariants + enforcement; write `nothing enforces it` under `Unverified` when unenforced), and **Deadfall** (abandoned/unreferenced code).
6. **Verify:** run `python3 scripts/collect_unknowns.py`, then `python3 scripts/run_checkers.py`. Fix proved defects or mark claims `Unverified` with a `Settle:` command. Report counts including zero.

## Handoff

End with a Session handoff action block (CONVENTIONS.md § Session handoff when `.sdlc/` exists, else `MAP.md` § What comes next), then stop.
