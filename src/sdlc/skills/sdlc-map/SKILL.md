---
name: sdlc-map
description: "Use when someone needs to understand an unfamiliar codebase, or has just joined the team that owns it. Maps one page per system and one story per entry point under `.sdlc/map/`, and installs four deterministic drift checkers. Never writes a page for an unopened hop."
disable-model-invocation: true
user-invocable: true
---
# Skill: sdlc-map

Read `.sdlc/CONVENTIONS.md` § Map pages (if `.sdlc/` exists). If `.sdlc/map/MAP.md` exists, read it before anything else; if it does not, step 3 installs it. Never edit application code. Link existing `ARCHITECTURE.md` / ADRs instead of restating decisions.

## The Four Gates

1. **Which arrival?** Ask before writing: *new joiner* (reading order), *on call* (symptom lookup), *changing a file* (one trail), or *deciding what to change* (map + deadfall). One page per arrival is usually enough.
2. **No page from an unopened hop.** Only record hops whose file and function you actually opened; label anything unreachable `Unverified` with the command that settles it.
3. **Discovery before documentation.** Survey read-only first; keep unmapped systems in a "not yet mapped" table.
4. **Checkers last, and failures are findings.** Never delete a claim to make a checker pass.

## Workflow

1. **Survey (read-only):** enumerate entry points (CLIs, routes, jobs, hooks), top two tree levels, existing enforcement (linters, types, tests), build/ship, and existing docs.
2. **Confirm target:** ask the arrival question and pick at most one entry point (<= 3 choices).
3. **Install (Tier-1, first run only):** run `sdlc map init` — it copies the bundle into `.sdlc/map/` and never overwrites. Then configure `pages`, `unknowns`, `tiers`, and `repositories` in `.sdlc/map/map.json`; add one line pointing at `.sdlc/map/MAP.md` if `AGENTS.md` exists. On later runs the bundle is already there and this step is a read.
4. **Walk one trail:** trace the chosen entry point hop by hop into a story page (`.sdlc/map/templates/story-page.md`).
5. **Draw map page (`.sdlc/map/templates/map-page.md`):** **Shape**, **Seams**, **Trails**, **The bog** (invariants + enforcement; write `nothing enforces it` under `Unverified` when unenforced), and **Deadfall** (abandoned/unreferenced code).
6. **Verify:** run `python3 .sdlc/map/scripts/collect_unknowns.py`, then `sdlc map check`. Fix proved defects or mark claims `Unverified` with a `Settle:` command. Report counts including zero.

## Handoff

End with a Session handoff action block (CONVENTIONS.md § Session handoff when `.sdlc/` exists, else `.sdlc/map/MAP.md` § What comes next), then stop.
