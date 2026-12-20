---
name: sdlc-map
description: "Use when someone needs to understand an unfamiliar codebase, or has just joined the team that owns it, or when an existing map needs maintaining. Works on any repo without .sdlc/ specs; maps one page per system and one story per entry point under `.sdlc/map/`, installs four self-contained drift checkers, and in maintain mode re-runs them, fixes drift and graduates at most one recorded correction into a checker."
disable-model-invocation: true
user-invocable: true
---
# Skill: sdlc-map

## When to use

Use to understand an unfamiliar codebase (map one entry point at a time), or to keep an existing map in repair (maintain mode: `.sdlc/map/map.json` exists, or `.sdlc/weeds.json` has open recorded corrections). Works on any repository, with or without `.sdlc/specs/`. Not for changing application code: never edit application code or the public `README.md`; link existing ADRs instead of restating them.

## Steps

0. Run `sdlc status --json`. Maintain mode needs `.sdlc/map/map.json` or `.sdlc/weeds.json`; with neither, use the first-map steps. If the user asked to maintain or re-check the map, use maintain mode.

**First map**

1. Run `sdlc map survey` (read-only): languages, entry points, top tree levels, existing docs, CI. Keep unmapped systems in a "not yet mapped" table.
2. Ask who the page is for: a new joiner (reading order), someone on call (symptom lookup), someone changing a file (one call path) or someone deciding what to change (map plus dead code). Pick at most one entry point.
3. Ask once, then run `sdlc map init` (first run only): it installs `.sdlc/map/` without touching the root `README.md` or overwriting files. Tune `.sdlc/map/map.json` only if needed; add one pointer line to `AGENTS.md` if it exists.
4. Walk the entry point hop by hop into a story page (`.sdlc/map/templates/story-page.md`). Record only hops whose file and function you opened; mark the rest `Unverified` with the command that settles it.
5. Fill the map page (`.sdlc/map/templates/map-page.md`): shape, boundaries, call paths, invariants with what enforces each (write `nothing enforces it` under `Unverified` when nothing does), and dead code. Link both pages from `.sdlc/map/pages/README.md`.
6. Run `python3 .sdlc/map/scripts/collect_unknowns.py`, then `sdlc map check`. Fix proved defects or mark the claim `Unverified` with a `Settle:` command, and report the counts, zero included. A failing checker is a finding: never delete a claim to make it pass.

**Maintain mode** (page edits need one yes; editing `map.json` or `config.json`, deleting a page or writing a checker needs a yes each time)

7. Open the cited file or function before changing a page. Fix what a machine can prove (moved paths, renamed symbols, broken links, section order); ask before deleting claims or changing invariants.
8. Run `sdlc weed list` (the open ones are the work queue) and `sdlc check`; a `ratchet-improved` or `ratchet-loose` finding means `sdlc ratchet update` can tighten a baseline. If mapped, run `sdlc map check`: it also runs the self-test of each checker a maintain run wrote. Exit `2` is drift in the checker list: stop and report. Exit `1` is a real finding or an uncaught planted violation: read the self-test blocks first.
9. Triage each `MISSING`, `STALE`, `BROKEN`, `UNREACHABLE`, `SHAPE`, `TOO LONG` or `LINE-NUMBER` finding in the code, apply proved fixes and report the counts before and after. Check that each invariant is still enforced (flag rows saying `nothing enforces it` after two runs) and that dead code is still unimported.
10. Ask before turning one recorded correction into a check, at most one per run: only an invariant a machine can decide, that is an open correction or that `sdlc review` named a gate candidate. Prefer the cheapest layer: a `.sdlc/config.json` option, then a linter or Semgrep rule, then a custom checker.
    - Write `.sdlc/map/scripts/check_<invariant>.py` (listed in `map.json` → `checkers`) or, with no map, `.sdlc/checkers/check_<invariant>.py` (listed in `config.json` → `gates.checkers`): stdlib only, `def violations(root: Path) -> list[str]`, exit `0` clean and `1` on violations.
    - Put a planted violation in the file, in a `PLANT` constant, and expose `--self-test`: it writes the planted violation to a temp dir, asserts `violations()` catches it and cleans up in `finally`. A checker that has never been seen failing may read nothing at all.
    - Prove both directions: `--self-test` catches the planted violation, and the plain run on the real tree is clean. Then `sdlc weed close <WEED-NNN>`; when mapped, replace `nothing enforces it` with the script path.
11. Run `collect_unknowns.py` when mapped and print a short summary (checkers, corrections open and closed, wrote, fixed, opened, needs you). A quiet run is a result: report the counts and the date.

## Rules

`sdlc rules map-pages` (what a map owns versus the architecture), `sdlc rules enforcement-hierarchy` (where a check belongs), `sdlc rules recorded-corrections-weeds`.

## Handoff

Run `sdlc status --next` and paste its output. After a maintain run that wrote a checker, put `sdlc check --strict` or `sdlc map check` into CI first. Then stop.
