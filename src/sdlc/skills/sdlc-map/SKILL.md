---
name: sdlc-map
description: "Use when someone needs to understand an unfamiliar codebase, or has just joined the team that owns it. Works on any repo without .sdlc/ specs; maps one page per system and one story per entry point under `.sdlc/map/`, and installs four self-contained drift checkers."
disable-model-invocation: true
user-invocable: true
---
# Skill: sdlc-map

Works on **any repository** — no `.sdlc/specs/` or full scaffolding required. Read `.sdlc/CONVENTIONS.md` § Map pages when present (or `sdlc show CONVENTIONS.md`). If `.sdlc/map/MAP.md` exists, read it first; otherwise step 3 installs it. Never edit application code or the repository's public `README.md`. Link existing `ARCHITECTURE.md` / ADRs instead of restating decisions.

## The Four Gates

1. **Which arrival?** Ask before writing: *new joiner* (reading order), *on call* (symptom lookup), *changing a file* (one trail), or *deciding what to change* (map + deadfall). One page per arrival is usually enough.
2. **No page from an unopened hop.** Only record hops whose file and function you actually opened; label anything unreachable `Unverified` with the command that settles it.
3. **Discovery before documentation.** Survey read-only first; keep unmapped systems in a "not yet mapped" table.
4. **Checkers last, and failures are findings.** Never delete a claim to make a checker pass.

## Workflow

1. **Survey (read-only):** run `sdlc map survey` to enumerate languages, entry points, top tree levels, existing docs, and enforcement/CI without modifying the tree.
2. **Confirm target:** ask the arrival question and pick at most one entry point (<= 3 choices).
3. **Install (Tier-1, first run only):** run `sdlc map init` — it installs `.sdlc/map/` (including `.sdlc/map/pages/README.md` as the self-contained map index and `.sdlc/map/unknowns/README.md`) without touching the repository's root `README.md` or overwriting existing files. Tune `pages`, `unknowns`, `tiers`, `forbid_line_citations`, and `repositories` in `.sdlc/map/map.json` only if needed; add one optional pointer line in `AGENTS.md` if it exists. If `.sdlc/config.json` is absent, offer `sdlc config init` as an optional follow-up.
4. **Walk one trail:** trace the chosen entry point hop by hop into a story page (`.sdlc/map/templates/story-page.md`) and link it from `.sdlc/map/pages/README.md`.
5. **Draw map page (`.sdlc/map/templates/map-page.md`):** **Shape**, **Seams**, **Trails**, **The bog** (invariants + enforcement; write `nothing enforces it` under `Unverified` when unenforced), and **Deadfall** (abandoned/unreferenced code). Link the new page from `.sdlc/map/pages/README.md`.
6. **Verify:** run `python3 .sdlc/map/scripts/collect_unknowns.py`, then `sdlc map check`. Fix proved defects or mark claims `Unverified` with a `Settle:` command. Report counts including zero.

## Handoff

End with a Session handoff action block (CONVENTIONS.md § Session handoff when `.sdlc/` exists, else `.sdlc/map/MAP.md` § What comes next), then stop.
