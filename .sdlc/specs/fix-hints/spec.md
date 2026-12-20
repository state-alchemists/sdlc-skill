# Feature Spec: Fix hints on findings

**Feature Key:** FIX
**Status:** approved 2026-12-20

## Why

A finding today says what is wrong and where, but rarely what to type. `ORD:REQ-001 has no IMPLEMENTS: header in any source file. (.sdlc/specs/orders/spec.md)` names no line in the spec, no header to write, no file to put it in. The model reads ANNOTATION.md (172 lines) to work it out, and a person gives up. Every fix the gate can compute from data it already holds should be printed with the finding.

## Requirements

- `REQ-001` (AC-019): The engine SHALL carry on every finding a `fix` string, which is empty only when no fix applies.
- `REQ-002` (AC-019): WHEN text output prints a finding with a non-empty fix, the CLI SHALL print the fix on the following line, indented two spaces and prefixed `fix: `.
- `REQ-003` (AC-016): WHEN `--json` output prints a finding, the CLI SHALL include its `fix` key.
- `REQ-004` (AC-019): The validator SHALL anchor each finding about one requirement, plan row, status line or Feature Key line at `<spec path>:<line>` of that line.
- `REQ-005` (AC-019): IF an active requirement has no `IMPLEMENTS:` or `COVERS:` tag, or a planned test is covered by no test file, THEN the validator SHALL give that finding a fix naming the exact `sdlc tag` command to run and, when the spec's `## Code Layout` declares paths, those paths, or, for a planned test, the one test file that already covers its requirement.
- `REQ-006` (AC-019): The engine SHALL build each fix only from the finding's own data, the project's files and its config, with no network call and no model (RULE-006).
- `REQ-007` (AC-019): The engine SHALL name, in a fix, only `sdlc` commands and flags that the installed version's argument parser accepts.
- `REQ-008` (AC-019): The engine SHALL give a non-empty fix to every check that can report an ERROR or a WARNING, except the checks listed in the No-fix table.
- `REQ-009` (AC-015): WHEN `sdlc review` lists a gate finding in its report, the engine SHALL show that finding's fix in the finding's row.
- `REQ-010` (AC-019): WHEN a code tag names the Feature Key of a draft spec, the validator SHALL give the `draft-with-code` finding a fix naming `sdlc spec approve <slug>` with the slug of that spec.

## Design & Contracts

### Output

```
ERROR: trace-code — ORD:REQ-001 has no IMPLEMENTS: header in any source file. (.sdlc/specs/orders/spec.md:7)
  fix: run `sdlc tag <file> ORD:REQ-001` on the source file that implements it (declared in Code Layout: app/orders/)
```

JSON: each finding object gains `"fix": "<text>"` (`""` when none). Grouped INFO lines in text output print no fix.

### How fixes are built

- **At the emitter, from structured data.** The code that reports a finding already holds the key, ID, path and line; it passes `fix=` when it reports. `report.add_error(check, message, location, fix="")` keeps the old call shape working.
- **No message parsing.** A fix is never derived by reading the message text back.
- **The completeness test enforces REQ-008.** It enumerates every check id that can be reported at ERROR or WARNING. Each must either produce a non-empty fix in a fixture that triggers it, or appear in the No-fix table. A new check without a fix fails the build.
- **Command test, for REQ-007.** Every fix in the test fixtures that starts with `sdlc ` is parsed by the real argparse parser (`parse_args`, nothing executed).

### Fix table (the checks people hit most; the full set is enforced by the completeness test)

| Check | Fix |
|-------|-----|
| `trace-code` | run `sdlc tag <file> KEY:REQ-NNN` on the source file that implements it (declared in Code Layout: `<paths>`) |
| `trace-test` | run `sdlc tag <file> KEY:REQ-NNN [KEY:UT-NNN]` on the test that checks it; the UT id is the plan row for that requirement, when one exists |
| `plan-coverage` | add a row `\| UT-NNN \| REQ-NNN \| <test name> \| <scenario> \|` under `## Test Plan`, using the next free UT id |
| `plan-test-uncovered` | run `sdlc tag <test file> KEY:UT-NNN`, when exactly one test file already covers the row's requirement; otherwise add `KEY:UT-NNN` to the `COVERS:` header of the test that implements that row |
| `ears` | the matching form: "write SHALL in uppercase", "split into REQ-NNN (next free id)", or the five canonical sentence forms |
| `feature-key` | add `**Feature Key:** <KEY>` on the line after the title |
| `dup-id` / `duplicate-id` / `recycled-id` | use the next free id, `REQ-NNN` / `UT-NNN` |
| `spec-status` | write `**Status:** draft`, `**Status:** approved` or `**Status:** approved YYYY-MM-DD` |
| `draft-with-code` | run `sdlc spec approve <slug>`, or remove the tags from `<first tagged file>` |
| `tag-continuation` | put every ID on line N, or continue on the next comment line with IDs and commas only |
| `dangling-tag` / `unknown-feature` | the known keys, or `sdlc status` when none fits |
| `unkeyed-tag` | write `KEY:REQ-NNN`, naming the key when exactly one spec defines that ID |
| `legacy-layout` | `/sdlc-init` (scaffolding only), then `/sdlc-adopt` |
| `no-config` | `sdlc init --config-only` |
| `tests-missing` | set `commands.test` in `.sdlc/config.json`, for example `"<detected test command>"` |
| `tool-missing` | the install line for that tool |
| `ratchet-improved` | `sdlc ratchet update` |
| `ratchet-regression` | `sdlc check --verbose` lists the new violations; fix them, or add each to `shape.allow` with a reason |
| `file-length`, `function-length`, `doc-length`, `dir-fanout` and the other shape checks | split it by responsibility, or add the path to `shape.allow` with a reason |
| `naming-*` | the rule in one line, with the matching row of the CONVENTIONS.md examples table |

### No-fix table

| Check | Why there is no fix |
|-------|---------------------|
| `custom-checker` | the project's own checker writes the message; the engine cannot know the fix |
| `semgrep-*`, `lizard-complexity`, `import-linter` | external tools own their messages and remedies |
| `config` | the message already quotes the offending key and the allowed values; that is the fix |

INFO findings need no fix and are not part of REQ-008.

## Where the change goes

*Not a `## Code Layout` table: these paths already have one elsewhere, and this feature adds no import edge.*

- `src/sdlc/checks/finding.py`: `Finding.fix`, `add_*(…, fix=)`, `to_dict`.
- `src/sdlc/artifacts/fix_text.py`: the wording of the trace, uncovered-test and draft fixes, as pure functions.
- `src/sdlc/traceability/`: fixes and line anchors for trace, plan, EARS, ID and status findings.
- `src/sdlc/checks/`: fixes for shape, naming, ratchet, tooling and runner findings.
- `src/sdlc/cli/formatters.py`: the `fix:` line in text output.
- `src/sdlc/workflow/review_report.py`: the fix in each Findings row.

Constraint: `traceability/` and `checks/` are at their file-count limits. Put fix text beside the emitter; do not add a file to either directory without asking.

## Test Plan

| ID | Req | Test Name | Scenario / Assertion |
|----|-----|-----------|----------------------|
| UT-001 | REQ-001 | test_finding_carries_fix | `Finding` default `fix == ""`; `add_error(..., fix="x")` keeps it |
| UT-002 | REQ-002 | test_text_output_prints_fix_line | a finding with a fix → next line is `  fix: …`; without one → no extra line |
| IT-001 | REQ-003 | test_json_findings_have_fix_key | every finding object in `check --json` has `fix` |
| UT-003 | REQ-004 | test_spec_findings_anchor_at_line | trace-code, plan-coverage, ears, feature-key, spec-status → `spec.md:<line>` of the offending line |
| UT-004 | REQ-005 | test_trace_fix_names_tag_and_layout | missing IMPLEMENTS with Code Layout `app/orders/` → fix has the `sdlc tag` command and `app/orders/`; without layout → the command only |
| UT-005 | REQ-006 | test_fix_building_is_offline | the fix suite runs with sockets disabled and no runner configured |
| UT-006 | REQ-007 | test_every_sdlc_command_in_a_fix_parses | each `sdlc …` fix from the fixtures parses with the real parser |
| UT-007 | REQ-008 | test_every_error_and_warning_check_has_a_fix | the completeness test: each ERROR/WARNING check from a trigger fixture has a fix, or is in the No-fix table |
| UT-008 | REQ-010 | case_draft_fix_names_spec_approve | a draft spec with a tagged file → the `draft-with-code` fix holds `sdlc spec approve demo` and the tagged path |
| UT-009 | REQ-005 | case_uncovered_test_fix_names_the_one_covering_file | one test file COVERS the row's REQ → `sdlc tag <that file> KEY:UT-NNN`; two files, or none → the `COVERS:` header text |
| IT-002 | REQ-009 | test_review_report_rows_show_fix | `sdlc review --deterministic-only` → the Findings row for `tests-missing` contains its fix |

## Not in this spec

- Choosing the best-matching file for a missing tag. The fix names declared Code Layout paths only, which is deterministic. Guessing by symbol names is a later idea.
