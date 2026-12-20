---
name: sdlc-map
description: "Use when someone needs to understand an unfamiliar codebase, or has just joined the team that owns it, or when an existing map needs maintaining. Works on any repo without .sdlc/ specs; maps one page per system and one story per entry point under `.sdlc/map/`, installs four self-contained drift checkers, and in maintain mode re-runs them, fixes drift and graduates at most one recorded correction into a checker."
disable-model-invocation: true
user-invocable: true
---
# Skill: sdlc-map

Two modes. With no map yet, or to map one more entry point, follow *Workflow*. With a map that needs keeping in repair (or `.sdlc/weeds.json` with open recorded corrections), follow *Maintain mode*. Which one? Look for `.sdlc/map/map.json`; if the user asked to maintain or re-check the map, it is maintain mode.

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

## Maintain mode

Works with a map (`.sdlc/map/MAP.md` + `.sdlc/map/map.json`) **or** standalone with `.sdlc/config.json` + `.sdlc/weeds.json`. If neither `map.json` nor `weeds.json` exists, stop and route to the map workflow above (or `sdlc config init` for config only). Never touch application code. Page edits need the user's say-so once; editing `map.json` or `config.json`, deleting a page, or writing a checker needs it each time.

1. **Evidence before edit:** open the cited file or function before changing a page. Fix what a machine can prove (moved paths, renamed symbols, broken links, section order); ask before deleting claims, changing invariants or writing a checker. Never delete a claim to go green: move it to `Unverified` with a `Settle:` command.
2. **Deterministic pass:** run `sdlc weed list` (the open register is the work queue) and `sdlc check`; a `ratchet-improved` or `ratchet-loose` finding means `sdlc ratchet update` can tighten a baseline. If `map.json` exists run `sdlc map check` (plain, then `--self-test`). Exit `2` is drift in the checker list, not a finding: stop and report. Exit `1` is a real finding or an uncaught plant: read the `== … --self-test` blocks first.
3. **Triage:** inspect each `MISSING`, `STALE`, `BROKEN`, `UNREACHABLE`, `SHAPE`, `TOO LONG` or `LINE-NUMBER` finding in the code, apply proved fixes, re-run step 2 and report the counts before and after. Diff entry points against the page's call paths, check that every invariant is still enforced (flag rows that still say `nothing enforces it` after two maintain runs) and that dead code is still unimported. A page that outgrew itself is a new map run, not a rewrite.
4. **Graduate one recorded correction into a check. One per run, with the user's yes:** only a mechanically decidable invariant that is an open weed or that `sdlc review` named a `Gate candidate`. Prefer the cheapest layer: an opinion in `.sdlc/config.json`, then a linter or Semgrep rule, then a custom checker.
   - Write `.sdlc/map/scripts/check_<invariant>.py` (registered in `map.json` → `checkers`) or, with no map, `.sdlc/checkers/check_<invariant>.py` (registered in `config.json` → `gates.checkers`). Stdlib only, `def violations(root: Path) -> list[str]`, exit `0` clean and `1` on violations.
   - **Plant the violation** in `PLANT` inside the file and expose `--self-test` (writes `PLANT` to a temp dir, asserts `violations()` catches it, cleans up in `finally`). A checker that has never been seen failing may read nothing at all.
   - **Prove both directions:** `--self-test` catches `PLANT`, and the plain run on the real tree is clean. Then `sdlc weed close <WEED-NNN>`; when mapped, replace `nothing enforces it` with the script path and settle the `Unverified` entry.
5. **Finish:** run `python3 .sdlc/map/scripts/collect_unknowns.py` when mapped, and print a compact summary (checkers, weeds open and closed, wrote, fixed, opened, needs you). A quiet run is a result: report the counts, zero included, and the date.

## Handoff

End with a Session handoff action block (CONVENTIONS.md § Session handoff when `.sdlc/` exists, else `.sdlc/map/MAP.md` § What comes next). After a maintain run that wrote a checker, put wiring `sdlc check --strict` or `sdlc map check` into CI first. Then stop.
