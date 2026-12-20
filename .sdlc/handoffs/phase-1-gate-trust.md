# Handoff: Phase 1 — gate trust

*For a fresh agent session at the repository root. Paste everything below the line as the first message.*
*Source: the redesign proposal "SDLC skill redesign" (claude.ai artifact). Bugs verified on `main` @ 5f31594, 2026-12-20.*

---

You are fixing the deterministic gate in sdlc-skill (this repository). This is Phase 1
of a redesign; later phases are NOT in scope. Read `AGENTS.md` and `.sdlc/rules.md` first.

## The repository follows its own method — obey it

- Stdlib only, Python 3.8+ (RULE-001). `black`, 88 columns. The shape limits in
  `.sdlc/config.json` apply to your code: about 300-line files, 50-line functions.
- RULE-003: every behaviour change lands with a regression test that you have SEEN FAIL
  with the fix reverted. In your report, give the command that showed it failing.
- RULE-004: assets exist once, in `src/sdlc/assets/`. Never copy them.
- Write the requirement change before the code, as quickfix deltas
  (template `.sdlc/templates/quickfix.md`; timestamp from `date -u +%Y-%m-%dT%H-%M-%SZ`):
  - `.sdlc/specs/validator/quickfix-<ts>.md` (key `VAL`) for bugs 1–4;
  - `.sdlc/specs/cli-engine/quickfix-<ts>.md` (key `CLI`) for items 5–9 (split it in two
    if it needs more than 3 requirement changes).
  Before writing each delta, grep the spec for the REQ that already states the behaviour
  and MODIFY it rather than adding a duplicate (for example, `CLI:REQ-002` lists the
  default shape limits). Keep each delta to 1–3 requirement changes.
- Tag the code per `.sdlc/ANNOTATION.md`: `IMPLEMENTS:` in source files, `COVERS:` in test
  files, with the spec's key. Do NOT run `sdlc promote`; that waits for approval.
- Done = `bin/test.sh` green AND `PYTHONPATH=src python3 -m sdlc check --strict` green
  on this repository.

## Work items

Traceability parsing lives in `src/sdlc/traceability/` (`spec_parse.py`, `tags.py`,
`patterns.py`, `coverage.py`). Reproduce each bug in a temporary directory before you
touch any code.

1. **A wrapped tag drops IDs silently.**
   ```
   # COVERS: X:REQ-001,
   #   X:UT-001
   ```
   `UT-001` is reported as uncovered. Fix: parse continuation comment lines that follow
   a tag line ending in `,`. A line that looks like a continuation but cannot be parsed
   must be an ERROR, never a silent drop.
2. **Letter-and-number IDs are ignored.** `E2E-A001` in a Test Plan row is never checked.
   One ID pattern must accept `PREFIX-[A-Z]?\d+` everywhere IDs are parsed (spec tables
   AND tags). Grep `patterns.py` and the other modules for every ID regex; do not fix
   just one copy.
3. **Duplicate test-plan IDs pass.** Two `UT-001` rows → new ERROR `duplicate-id`,
   anchored at the spec file and line of the second row.
4. **Prose under `## Test Plan` is read as IDs.** The line
   "Retired: `UT-048`–`UT-052`" produces `plan-test-uncovered`. Read plan IDs ONLY from
   the first column of table rows in that section. Scope `## Non-Functional Requirements`
   the same way (NFR IDs only from that section's table).
5. **The deterministic review report hides its findings.** `sdlc review --deterministic-only`
   on a repo with `commands.test` empty prints "1 warnings" in Verification Evidence, but
   the Findings table is empty and the COMMENT verdict gives no reason. Every gate finding
   must appear as a Findings row, and the verdict must name the rule that set it
   (`src/sdlc/workflow/review.py`, `src/sdlc/assets/templates/review-report.md`).
6. **`naming-action-prefix` flags real verbs:** `generate`, `persist`, `flush`, `setup`,
   `coerce`, `wait`, `import`. Extend the verb list in
   `src/sdlc/config/schema/words.py`; add a test case for each verb.
7. **Specs need their own length limit.** Add `shape.max_spec_lines` (default 450),
   separate from `max_document_lines` (250), which keeps applying to steering documents.
   Covers the config schema, the migration (`src/sdlc/config/schema/migrate.py`), the
   shipped default (`src/sdlc/assets/config.json`), `CONVENTIONS.md`'s limits table
   (with a "why that number" line), and tests.
8. **Naming checks are advisory by default** (decided 2026-12-20: naming is where the
   false positives are; size limits stay as they are). Add a third severity, `info`:
   reported, never fails `--strict`. Today `parse_severity`
   (`src/sdlc/config/schema/coerce.py`) accepts only `warning` and `error`. Then set
   `naming.severity` to `info` in the `standard` preset (`src/sdlc/config/presets.py`)
   and in the shipped `src/sdlc/assets/config.json`; `strict` stays `error`. Do NOT
   change this repository's own `.sdlc/config.json`: existing project configs are
   project-owned and keep their value. Tests: `info` naming findings leave
   `check --strict` at exit 0; `warning` still exits 1.
9. **Nested checkouts are scanned as part of the project.** With a git worktree at
   `.claude/worktrees/gate-trust/` inside the repository, `sdlc check --strict` on the
   main checkout went from 0 errors to 5 `ratchet-regression` errors and 145 warnings,
   because it read the worktree's copy of every file. Rule: skip any directory below the
   root that contains a `.git` entry, whether a directory (a nested repository) or a file
   (a worktree or submodule). Several walkers exist: `traceability/tags.py`,
   `traceability/base.py` (default excludes), `checks/shape/files.py`,
   `checks/shape/documents.py`, `config/tooling.py`, `map/survey.py`. Put the rule in one
   helper they all call, and add one test per walker with a nested `.git` file and one
   with a nested `.git` directory.

## Safety

- Before changing the validator, save `PYTHONPATH=src python3 -m sdlc check --json` run
  over THIS repository; afterwards, diff it. Explain every finding that appears or
  vanishes. A gate fix that turns our own check silently greener is a bug.
- Out of scope: skill prose, the wording of `CONVENTIONS.md` beyond bug 7, command names,
  and every rename or merge in the redesign proposal.
- Work on branch `fix/gate-trust`, one commit per bug. Do not push or open a PR.
- If a fix needs a design decision not written here, stop and ask. Do not guess.

## Report when you stop

For each bug: the repro command, the failing-test output before the fix, the passing
output after it, and the files changed. Then the before/after diff of the self-check,
and the two quickfix delta paths, awaiting approval to promote.
