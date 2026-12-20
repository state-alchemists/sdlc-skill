# Feature Spec: Adopt: survey and import

**Feature Key:** IMPORT
**Status:** approved 2026-12-20

Someone arriving with a Kiro, Spec Kit or OpenSpec project, with this tool's own old layout, or with plain untraced code, should get from `/sdlc` to reviewed draft specs without reading the conventions first. `sdlc adopt survey` says which part of the code to adopt first. `sdlc adopt import` turns another tool's specs into draft specs, changing only what the grammar forces and recording everything else for the author to fix before approving.

## Requirements

- `REQ-001` (AC-014): WHEN `sdlc adopt survey` runs, the CLI SHALL list each subsystem with its source file count, line count, tagged file count and the count of files elsewhere that import it, and write nothing; a subsystem is a top-level directory, except that a source root and a directory whose code lies in one subdirectory only give way to their subdirectories, and a dot-directory is none.
- `REQ-002` (AC-014): The survey SHALL order its subsystems by inbound import count, highest first, then by fewer lines, and end with the one next step naming `/sdlc-adopt` and the first subsystem that is not fully tagged.
- `REQ-003` (AC-014): WHEN `sdlc adopt import <kiro|speckit|openspec>` runs, the CLI SHALL write one draft spec per source spec, with a claimed Feature Key, an `**Imported from:** <source path>` line, and only the requirements, test-plan table and `## Still to write` fields the source supplies, none holding a `{{` placeholder, leave every source file where it is, and exit 2 naming each source spec it could not import.
- `REQ-004` (AC-014): The import SHALL turn each Kiro acceptance criterion, Spec Kit `FR-NNN` and OpenSpec requirement into one requirement, each OpenSpec scenario, and each Spec Kit scenario whose story an `FR` names, into a test-plan row linked to its requirements and with no test name, keep every other Spec Kit scenario under `## Background`, and change only `THEN` after `WHEN`, `MUST NOT` and `MUST`.
- `REQ-005` (AC-014): IF a source requirement holds other than one `SHALL`, THEN the import SHALL keep it as one requirement in the words of the source and record `N SHALLs: split` or `no SHALL: rewrite` in its Imported IDs row.
- `REQ-006` (AC-014): Each imported spec SHALL carry an `## Imported IDs` table of `ID`, `Original` and `Note` with one row per requirement, which the validator ignores.
- `REQ-007` (AC-014): WHEN an imported spec names a source file, the engine SHALL stop listing that file as a foreign spec in `sdlc status` and stop reading it as a spec.
- `REQ-008` (AC-014): WHEN `sdlc adopt import legacy` runs, the CLI SHALL move each legacy artifact to its canonical path, with `git mv` inside a repository, keeping its content and status, and exit 2 moving nothing when a target exists.
- `REQ-009` (AC-016): WHEN `--dry-run` is given, the CLI SHALL list what it would create or move and write nothing.
- `REQ-010` (AC-014): WHEN an import has written its draft specs, `sdlc check` without `--strict` SHALL exit 0.

## Non-Functional Requirements

| ID | Requirement | Target | Validated By |
|----|-------------|--------|--------------|
| NFR-001 | An import changes no word of a source requirement beyond the three listed | the requirement text equals the source text after the listed substitutions | unit tests on the real fixtures |

## Code Layout

| Path | Owns | Depends on |
|------|------|------------|
| `src/sdlc/adopt/survey.py` | The subsystem survey | `checks/layers.py`, `checks/shape/files.py`, `checks/traceability.py`, `artifacts/symbols/` |
| `src/sdlc/adopt/importer.py` | Finds the source specs, writes one draft per source, reports | `adopt/model.py`, `adopt/kiro.py`, `adopt/speckit.py`, `adopt/openspec.py`, `adopt/render.py`, `adopt/legacy.py`, `artifacts/spec_verbs.py`, `artifacts/keys.py`, `status/foreign.py`, `traceability/config.py` |
| `src/sdlc/adopt/kiro.py` | Reads a Kiro `requirements.md` | `adopt/model.py` |
| `src/sdlc/adopt/speckit.py` | Reads a Spec Kit `spec.md` | `adopt/model.py` |
| `src/sdlc/adopt/openspec.py` | Reads an OpenSpec `spec.md` | `adopt/model.py` |
| `src/sdlc/adopt/model.py` | What an importer reads, and the SHALL count | stdlib |
| `src/sdlc/adopt/render.py` | Writes the imported content into the draft | `adopt/model.py` |
| `src/sdlc/adopt/legacy.py` | Moves the old layout | `status/foreign.py`, `traceability/config.py`, `traceability/patterns.py` |
| `src/sdlc/artifacts/imported_from.py` | Which source files imported specs name | stdlib |
| `src/sdlc/status/foreign.py` | Stops listing an imported source as a foreign layout | `artifacts/imported_from.py`, `traceability/config.py` |
| `src/sdlc/traceability/spec_key.py` | Stops reading an imported source as a spec | `artifacts/imported_from.py` |
| `src/sdlc/cli/commands/status.py` | `sdlc adopt survey` and `sdlc adopt import` | `adopt/survey.py`, `adopt/importer.py` |

## Design & Contracts

- **API / CLI surface:** `sdlc adopt survey [--json]`; `sdlc adopt import <kiro|speckit|openspec|legacy> [path] [--dry-run] [--json]`. `path` limits an import to one source spec. `--json` prints one object with `ok`, `message` and the same list as the text.
- **Correctness:** an import is idempotent: a source that an imported spec already names is no longer found, so a second run reports that none is left to import. The Imported IDs table keeps the source's own IDs, so an author can trace each requirement back.
- **Mapping:** Kiro: `WHEN x, THEN y SHALL z` becomes `WHEN x, y SHALL z`; the introduction, glossary and user stories go under `## Background`. Spec Kit: `MUST NOT` becomes `SHALL NOT`, `MUST` becomes `SHALL`; an acceptance scenario becomes a plan row linked to the requirements its story names, and otherwise stays under `## Background` for the author to map. OpenSpec: each `### Requirement:` sentence is one requirement; each `#### Scenario:` is a plan row under it.
- **Entities:** none.

## Test Plan
*Test naming convention: `case_<behaviour_stated_as_a_sentence>` using `tests/harness.py`.*

| ID | Req | Test Name | Scenario / Assertion |
|----|-----|-----------|----------------------|
| UT-001 | REQ-001 | `case_survey_lists_each_subsystem_and_writes_nothing` | a project with two directories, one imported by the other → files, lines, tagged and inbound per directory; no file changes |
| UT-002 | REQ-002 | `case_survey_orders_by_dependence_then_size_and_names_the_next_step` | the imported directory is first; equal counts put the smaller first; the next step names `/sdlc-adopt` and it |
| UT-003 | REQ-003 | `case_import_writes_a_draft_per_source_and_leaves_the_source` | the real Kiro, Spec Kit and OpenSpec fixtures → a draft with a claimed key and `**Imported from:**`; the source files are byte-identical |
| UT-004 | REQ-004, NFR-001 | `case_each_kind_maps_to_the_counts_it_should` | Kiro 19 requirements; Spec Kit 8 requirements, 0 rows and 10 scenarios under Background; OpenSpec 3 requirements and 15 rows; text equals the source after the listed substitutions |
| UT-005 | REQ-005 | `case_a_requirement_with_two_shalls_stays_one_and_is_noted` | Spec Kit FR-002, FR-004 and FR-008 → `2 SHALLs: split`; a source line with no SHALL → `no SHALL: rewrite` |
| UT-006 | REQ-006 | `case_imported_ids_table_is_ignored_by_the_validator` | an `## Imported IDs` table naming IDs → no finding about them |
| UT-007 | REQ-007 | `case_an_imported_source_is_no_longer_foreign_or_a_spec` | after the import `sdlc status` lists no foreign entry, and the Spec Kit source raises no `feature-key` finding |
| UT-008 | REQ-008 | `case_legacy_import_moves_each_artifact_or_refuses` | a legacy layout → each artifact under `.sdlc/`; an existing target → exit 2 and nothing moved |
| UT-009 | REQ-009 | `case_dry_run_and_json_report_without_writing` | `--dry-run` writes no file and lists the paths; `--json` carries the same list |
| UT-010 | REQ-010 | `case_check_exits_zero_after_each_import` | `sdlc check` without `--strict` exits 0 after each of the three imports |
| UT-011 | REQ-001 | `case_a_lone_package_under_src_is_split_into_its_subpackages` | `src/myapp/{core,api,cli}` → three subsystems, inbound 2, 1, 0 in that order, imports by package name and by `..` both counted; a `cmd/tool` wrapper with its own `main` gives `cmd/tool` and its subdirectories |
| UT-012 | REQ-001 | `case_dot_directories_and_directories_without_code_are_not_subsystems` | `.github` and a docs-only directory are not listed; root files are `(project root)` |
| UT-013 | REQ-003 | `case_every_imported_draft_can_be_approved_once_its_notes_are_cleared` | each fixture imported, its Notes cleared (Spec Kit: the three two-SHALL requirements split), then `sdlc spec approve` succeeds; with the Notes left it refuses naming only them; no Code Layout heading when the source has none |
| UT-014 | REQ-004 | `case_a_spec_kit_scenario_is_linked_to_a_requirement_or_kept_as_background` | the fixture has no test-plan row with an empty Req cell and its ten scenarios sit under Background; a source whose FR names `User Story 2` links that story's scenario to the FR |
| UT-015 | REQ-008 | `case_documents_already_at_docs_root_are_not_legacy` | with `layout.docs_root` set to `docs`, `docs/product.md` and `docs/adr` are not legacy: `adopt import legacy` reports nothing to move and `status` names no `/sdlc-adopt` |
| UT-016 | REQ-003 | `case_a_source_that_cannot_be_imported_fails_the_run` | two OpenSpec sources, one whose slug is taken → exit 2 with a `skipped` line naming it, the other draft written, the taken spec unchanged |
| UT-017 | REQ-008 | `case_spec_kit_specs_are_not_moved_as_legacy` | the Spec Kit fixture, `adopt import legacy` → nothing moved, exit 2, the message names `sdlc adopt import speckit`; with a `specs/old-billing/design.md` beside it, that folder alone is legacy in `status` and is moved |
