# Phase 3 handoff: the CLI takes the bookkeeping

*Written 2026-12-20 for the implementing session. Branch: `feat/phase-3` (stacked on `feat/sdlc-router`, PR #53). Start this only after fix-hints (FIX) is reported: tracks B and C touch the same tag parser and finding emitters.*

## Goal

A skill or a person should never hand-write a spec skeleton, a Feature Key claim, a status line, a tag header or an ID list. Each becomes one CLI verb that is right by construction. Today these are prose rules in CONVENTIONS.md and ANNOTATION.md, and the model gets them wrong: headers reach 15–18 lines, wrapping drops IDs, and new specs ship without a `**Status:**` line because the template has none.

## Already done on this branch

- `sdlc rules <topic>` (ASSET:REQ-004..007) and the router reading `read` with it (SKILL:REQ-022). Commit `074293f`.

## Rules (same as Phases 1 and 2)

- One SHALL per requirement. Write each change as a quickfix delta or a new spec with `**Status:** draft`. Promote by hand where `sdlc promote` falls short: it drops ADDED test-plan rows, and it cannot place skill-prompts REQs under the exemption heading.
- RULE-003: every behaviour change has a test you saw FAIL with the change reverted. RULE-001: stdlib only.
- `traceability/` and `checks/` are already over their 10-file limit (11 each), and `cli/commands/` is at 10. Add no file there. Put new command handlers in `cli/commands/artifacts.py`, which already owns `init`, `key` and `promote`, and new logic in `src/sdlc/artifacts/` (5 files).
- Keep `bin/test.sh` green and `PYTHONPATH=src python3 -m sdlc check --strict` at 0 errors and 0 warnings. Commit with the Co-Authored-By trailer. Do not push. Stop and report after each track.

## Track A — `sdlc spec new | delta | approve` (spec: cli-engine is full, so make a new spec `spec-verbs`, key to claim, e.g. `SPECV`)

Decided:
- `sdlc spec new <slug> --key KEY [--name "Title"] [--dry-run] [--json]`
  - Refuse with exit 2 when `.sdlc/specs/<slug>/spec.md` exists, and name `sdlc spec delta <slug>`.
  - Claim the key through `claim_feature_key`. A key already claimed for this slug is fine. A key claimed for another slug means exit 2 and nothing written.
  - Render the project's `.sdlc/templates/spec.md`, or the shipped copy when the project has none. Fill `{{FEATURE_NAME}}`, `{{KEY}}` and `{{TODAY}}`, and leave every other placeholder for the author.
  - Write `**Status:** draft` under the Feature Key line. Add that line to the shipped template as well (ASSET bundle), so hand-made specs get it too.
- `sdlc spec delta <slug> [--dry-run] [--json]`
  - Refuse with exit 2 when no spec exists, and name `sdlc spec new`.
  - Write `quickfix-<UTC timestamp>.md` beside the spec from the quickfix template, filling date, slug, key and `**Promoted**: no — kept standalone`.
  - Print the next free REQ ID. Reuse `status/feature.py:get_feature_status`; do not count again.
- `sdlc spec approve <slug> [--json]`
  - Set the status line to `**Status:** approved <today>`, adding the line when it is missing.
  - Refuse with exit 2, naming each problem, when the spec still holds a `{{` placeholder, or when the validator reports an ERROR located in that spec file that is not a trace or coverage finding (approving before code exists is the point).
  - Approving an approved spec is a no-op that exits 0.
- Skills: `sdlc-spec` and `sdlc-quickfix` call these verbs instead of describing the file by hand. Each skill change needs its test in `tests/test_skill_prompts.py`. The skill-prompts spec is exempt from the size limit.

## Track B — ID ranges and an optional `SPEC:` line (validator spec, VAL)

Decided:
- Grammar: `KEY:REQ-001..005`, with the same prefix on both ends and only digits after `..`. It is valid in `IMPLEMENTS:` and `COVERS:` and expands inclusively. An end below the start, or a mixed prefix, is a `tag-range` ERROR.
- Each expanded ID is checked like a listed one: dangling, duplicate and coverage checks apply to every ID in a range.
- A file that carries `IMPLEMENTS:`/`COVERS:` and no `SPEC:` line traces exactly as one with it, because the key names the spec. Find what `SPEC:` drives today (scoping? `--feature`?) and keep that working from the keys. Existing `SPEC:` lines stay valid. Do not remove them from this repo in this track.
- `@sdlc` inline roll-up is out of scope (Phase 4).

## Track C — `sdlc tag <file> <ID>...` (new behaviour; same spec as Track A)

Decided:
- `sdlc tag <file> <ID-or-range>... [--role implements|covers] [--dry-run] [--json]`. The role defaults from the file's classification: a test file gets `COVERS`, anything else `IMPLEMENTS`.
- Write or merge one header in the file's comment syntax, from `.sdlc/config.json` `comments` and the defaults. It goes after a shebang, an encoding line, a licence block and a Python module docstring: the placement rules now in ANNOTATION.md § Placement anchors and § Header mechanics.
- Merging keeps every existing ID and adds the new ones, sorted, written as ranges where consecutive. Keep lines under the project's line-length opinion by splitting at a comma, never mid-ID. Running it twice leaves the same file.
- Refuse with exit 2, writing nothing, any ID that no spec defines, and any file type ANNOTATION.md § Formats that cannot carry a comment lists.
- Test against real headers in this repo: copy `src/sdlc/traceability/engine.py` and a test file into a temp dir and tag them.
- Once B and C land: fix-hints' trace fix text (FIX:REQ-005) should name `sdlc tag <file> <ID>`. Make that change as a MODIFIED FIX requirement.

## Track D — small items (any spec that has room; cli-engine is full)

- `sdlc init` records a shape baseline the first time it runs on a project with source files and no `.sdlc/ratchet.json`: the same thing `sdlc ratchet update` writes, and it says so. `--no-baseline` skips it. This is what keeps `implement` from failing on lint debt that was already there.
- `sdlc init --dry-run` prints `would create:` and the list, not `copied=N`.

## Report back

Commits, deviations with the reason for each, and anything you exempted. Then stop. I review each track before the next.
