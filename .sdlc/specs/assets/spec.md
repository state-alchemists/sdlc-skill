# Feature Spec: Shipped asset access

**Feature Key:** ASSET

A skill often needs a file the package ships — `CONVENTIONS.md` on a first run, `templates/spec.md` while drafting, `map/MAP.md` before `sdlc map init` — but the project has no copy yet. `sdlc show` prints the installed asset without scaffolding the project.

## Requirements

- `REQ-001` (AC-014): WHEN `sdlc show <path>` names a file inside the installed asset bundle, the CLI SHALL print that file and exit `0`.
- `REQ-002` (AC-014): IF the path is absent, absolute, or contains `..`, THEN the CLI SHALL print an error and exit `2`.
- `REQ-003` (AC-014): WHEN `--json` is given, the CLI SHALL emit `{"ok": true, "path": "...", "content": "..."}` for a found asset and `{"ok": false, "message": "..."}` otherwise.
- `REQ-004` (AC-014): WHEN `sdlc rules <topic>` names one `## ` section of `CONVENTIONS.md` or `ANNOTATION.md`, by its GitHub anchor or by one whole word of it, the CLI SHALL print only that section and exit `0`.
- `REQ-005` (AC-014): The `sdlc rules` command SHALL read the project's `.sdlc/` copy of each document when it exists, and the shipped copy otherwise.
- `REQ-006` (AC-014): WHEN `sdlc rules` is given no topic, the CLI SHALL list every topic it can print with the document it comes from.
- `REQ-007` (AC-014): IF a topic matches no section or more than one, THEN the CLI SHALL name the topics to choose from and exit `2`.

## Code Layout

| Path | Owns | Depends on |
|------|------|------------|
| `src/sdlc/cli/commands/show.py` | `sdlc show` argument handling and path safety; `sdlc rules` section lookup | `config/` |
| `src/sdlc/assets/` | The shipped files it prints | stdlib |

## API Surface

| Method | Path | Request | Response | Auth |
|--------|------|---------|----------|------|
| CLI | `sdlc show` | `<path> [--json]` | The file's text or JSON; exit `0`/`2` | none |
| CLI | `sdlc rules` | `[topic] [--root DIR] [--json]` | One section, or the topic list; exit `0`/`2` | none |

## Error Handling

| Condition | Status | Body |
|-----------|--------|------|
| Unknown, absolute, or escaping path | exit 2 | The path, and that no shipped asset answers it |
| Bundle missing from the package | exit 2 | The asset root and the reinstall line |
| Rules topic matches no section, or several | exit 2 | The topics to choose from |

## Correctness

- **Validation:** the path is confined to the asset bundle; `..` and absolute paths are refused before a read.
- **Uniqueness:** the bundle is the only source; the command never writes.
- **Idempotency:** `show` and `rules` are read-only.

## Entities

None — paths and file contents are strings.

## Test Plan

*Test naming convention: `case_<behaviour_stated_as_a_sentence>` using `tests/harness.py`.*

### Unit Tests
| ID | Req | Test Name | Input | Expected |
|----|-----|-----------|-------|----------|
| UT-001 | REQ-001 | `case_show_prints_a_shipped_asset` | `sdlc show CONVENTIONS.md` | exit 0 and the conventions text |
| UT-002 | REQ-002 | `case_show_refuses_unknown_and_escaping_paths` | `nope.md` and `../pyproject.toml` | exit 2 and no file content |
| UT-003 | REQ-003 | `case_show_json_carries_path_and_content` | `sdlc show templates/spec.md --json` | a JSON object with path and content |
| UT-004 | REQ-004 | `case_rules_prints_one_section` | anchors, `FILE.md#anchor`, one word, every anchor `sdlc status` names | exit 0 and exactly one section |
| UT-005 | REQ-005 | `case_rules_prefers_the_projects_own_copy` | an edited `.sdlc/CONVENTIONS.md`, no `.sdlc/ANNOTATION.md` | the project's text; ANNOTATION from the bundle |
| UT-006 | REQ-006 | `case_rules_lists_every_topic` | `sdlc rules`, `sdlc rules --json` | topics from both documents, with their source |
| UT-007 | REQ-007 | `case_rules_refuses_unknown_and_ambiguous_topics` | `nosuch`; `comment` | exit 2 and the candidate topics |

### Integration Tests
N/A — the command reads the package it ships in.

### End-to-End Tests
N/A — no live agent invocation.

### Property-Based Tests
N/A — no property-testing framework configured.

### Design Property Coverage
| Property | Covered By | Notes |
|----------|------------|-------|
| Validation | UT-002 | traversal refused |
| Uniqueness | UT-001 | one bundle, read-only |
| Idempotency | UT-001, UT-003 | no writes |

### Test Data Strategy
- **Fixtures**: the installed asset bundle itself.
- **Synthetic data**: an impossible path and an escaping path.
- **Cleanup**: none needed; the command is read-only.
