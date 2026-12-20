# Phase 4 handoff: import and merge

*Written 2026-12-20 for the implementing session. Branch: `feat/phase-4` (stacked on `feat/phase-3`, PR #54). Same review loop as Phase 3: one track, stop and report, review, then the next.*

## Goal

Someone arriving with a Kiro, Spec Kit, OpenSpec or old-layout project, or with plain untraced code, gets from `/sdlc` to reviewed draft specs without reading the conventions first. Fewer skills, each one short, in everyday words.

## Rules (unchanged)

- One SHALL per requirement. Every change goes through a delta made with `sdlc spec delta` or a new spec made with `sdlc spec new`. Promote by hand where `sdlc promote` falls short.
- RULE-003: every behaviour change has a test you saw fail with the change reverted. RULE-001: stdlib only. RULE-005: the installer never removes a skill it does not own.
- ADR-001: no skill starts another. A merged skill is one skill with modes, not a skill that calls another.
- Directory limits:
  - `traceability/`, `checks/`, `cli/commands/` and `workflow/` are full.
  - A new subsystem may get its own directory (for example `src/sdlc/adopt/`).
  - Command handlers go in an existing `cli/commands/*.py` that has room (`status.py` suits the read-only `adopt survey`), or a file there gets split first. Ask before splitting.
- Keep `bin/test.sh` green and `sdlc check --strict` at 0 errors and 0 warnings. Commit with your trailer. Do not push. Stop after each track.

## Track A: merge `quickfix` into `spec`, and `tend` into `map` (eight skills, including `/sdlc`)

- **`/sdlc-spec`** covers both cases. Its first step, `sdlc status --json --feature <name>`, says whether this is a new spec or a delta. A new spec uses `sdlc spec new`; a change to an existing spec uses `sdlc spec delta`, then the quickfix steps (fill the delta, `sdlc check`, promote with `sdlc promote` after implementation). The quickfix template and `sdlc promote` stay.
- **`/sdlc-map`** gains a maintain mode, covering what `/sdlc-tend` did: re-run checkers, triage drift, shrink baselines, and graduate weeds into at most one checker or opinion. Name the mode in plain words; the design calls it `--maintain`.
- **Installer.** Remove `sdlc-quickfix` and `sdlc-tend` from the shipped skills and add them to `RETIRED_SKILLS`, so an upgrade removes old copies. Write this as an installer delta with a test that upgrades over a home holding both old skills.
- **Everything that names the old skills now names the new ones:**
  - `sdlc status` routes (`status/route.py`);
  - fix texts;
  - CONVENTIONS.md;
  - README, AGENTS.md, product.md;
  - every skill's handoff;
  - the skill-prompts spec (MODIFIED or REMOVED REQs, not deleted lines; retire in place as the template says).
- **Golden evals.** Fold the six cases in `evals/golden/sdlc-quickfix` and `evals/golden/sdlc-tend` into the `sdlc-spec` and `sdlc-map` folders; keep three to five per skill, and keep the strongest. Every case must still fail against an empty output folder.
- Write an ADR in `.sdlc/docs/adr/` recording the merge and why (the CLI now tells new from delta, so two skills no longer answer two questions).

## Track B: `sdlc adopt survey` and `sdlc adopt import <kind>` (new spec, e.g. `adopt-import`, key `IMPORT`)

### Survey

`sdlc adopt survey [--json]` is read-only. It proposes subsystems and an order to adopt them in.
- **Reuse, don't rewrite:** `sdlc map survey` (repository facts), the import graph the layout-dependency check builds, and `collect_project_files`.
- **A subsystem** is a top-level directory under the source roots. Show files, lines, how many files already carry tags, and inbound import count.
- **Order:** the most depended-upon first (its specs then describe what the others rely on). Ties go to the smaller subsystem first.
- It ends with the one next step, through `sdlc status --next` wording: adopt the first subsystem with `/sdlc-adopt`.

### Import

`sdlc adopt import <kiro|speckit|openspec|legacy> [path] [--dry-run] [--json]`.

**Foreign kinds (kiro, speckit, openspec).**
- Write one new spec per source spec, with `**Status:** draft`, through the same code as `sdlc spec new` (key claimed, template sections present).
- Leave the source files where they are: the other tool may still use them.
- Each imported spec carries `**Imported from:** <source path>`. Foreign-layout detection then skips any source that an imported spec names, so `sdlc status` stops routing to import once it is done.

**Mapping, verbatim except the listed mechanical changes.**
- **Kiro:** each numbered acceptance criterion becomes one REQ. `WHEN x, THEN y SHALL z` becomes `WHEN x, y SHALL z`. The user story and glossary go under a `## Background` section.
- **Spec Kit:** each `FR-NNN` becomes one REQ. `MUST` becomes `SHALL` and `MUST NOT` becomes `SHALL NOT`. Acceptance scenarios become test-plan rows with no test name yet.
- **OpenSpec:** each `### Requirement:` sentence becomes one REQ. Each `#### Scenario:` becomes a test-plan row under it.
- **Do not reword.** A source line with two SHALL/MUST stays one REQ and is reported (see Aliases). The author splits it during review; that is the point of `draft`.

**Aliases.** Each spec gets an `## Imported IDs` table: `| ID | Original | Note |`. `Original` holds the source's own ID (Kiro `1.2`, `FR-004`, or the OpenSpec requirement title). `Note` holds anything the author must fix, such as "two SHALLs: split", or "no SHALL: rewrite". The validator ignores this section.

**First run never red (design principle 6).** After an import, `sdlc check` without `--strict` exits 0.
- Find which checks would make an imported draft an ERROR (single-SHALL? EARS?). Make them WARNINGs for `draft` specs only, and still ERRORs once approved.
- Approving is the moment the shape must be right, and `sdlc spec approve` already blocks on spec-located ERRORs. So after approval the gate enforces the same rules as before; only the timing moves.
- Write this as a VAL delta.

**Legacy kind** (this tool's own old layout):
- `git mv` each artifact that `get_legacy_artifacts` reports to its canonical path, or a plain move outside git or when the source is untracked.
- Keep the content and IDs. Keep the status as it is; a missing status line means approved, as before.
- Refuse a target that exists. `--dry-run` lists the moves.

**Tests** use the real fixtures in `tests/fixtures/foreign/` (see `SOURCES.md`). Do not invent foreign files. If a case needs another real file, add it to SOURCES.md with its repository, commit and licence.

**Skill.** `/sdlc-adopt`'s existing-specs path calls `sdlc adopt survey` and `sdlc adopt import`, then asks the user to review each draft and approve it with `sdlc spec approve`. Its brownfield path calls `adopt survey` and adopts one subsystem per run.

## Track C: plain words, and short skills

- **Every skill takes the five-part shape:**
  1. When to use, and when not: one line each.
  2. Step 0: `sdlc status --json` (plus `--feature` where it applies); stop on a wrong state and say why.
  3. Steps: each one asks the user something or runs one command.
  4. Rules by reference: `sdlc rules <topic>`.
  5. Handoff: print `sdlc status --next`.
- **No skill pre-loads a document.** No "Read CONVENTIONS.md"; the line is `sdlc rules <topic>` at the step that needs it.
- **Lower the skill line cap from 120 to 60** in `test_skill_prompts.py`, as a MODIFIED SKILL requirement.
- **Plain words in skill prose, help text, CONVENTIONS.md and ANNOTATION.md.** Command names and `## ` section anchors that `sdlc status` names keep working; a test guards READ_BY_STATE.

| Today | Plain word |
|-------|------------|
| Tier-1 / Tier-2 / Tier-3 | ask per item / ask once / no need to ask |
| Mode A, A tail, B, C | relocate, finish setup, document from code, tag code |
| weed, garden, tend | recorded correction, maintain (`sdlc weed` keeps its name) |
| bog, deadfall, trails, seams, arrival | invariants, dead code, call paths, boundaries, audience |
| PLANT | planted violation (self-test) |
| ratchet | baseline (`sdlc ratchet` keeps its name) |
| P0–P9 placement anchors | handled inside `sdlc tag`; not the reader's concern |
| S-I-D, A/HC/LC | "verb first, specific, no abbreviations", with the examples table kept |

- If renaming a CONVENTIONS heading changes an anchor, update READ_BY_STATE in the same commit.
- Run the eval lint, and keep every golden case's checks passing their own empty-output test.
- Update the eval rubrics only where they quote an old word.

## Track D: small CLI items

- `sdlc check --only trace` is an alias of `sdlc validate`; `validate` stays.
- `sdlc init --minimal` writes only `.sdlc/config.json` (today's `--config-only`). Both old forms stay.
- `--help` text for `implement`, `ratchet` and `weed` says plainly what each does.
- Deferred, do not do: `sdlc eject templates` (serving templates from the package). `init` copying templates is relied on by every existing project.

## Report back

After each track, report:
- your commits;
- your deviations, with the reason for each;
- what you exempted;
- for Track B, the import output for each fixture: how many REQs, and how many Notes.
