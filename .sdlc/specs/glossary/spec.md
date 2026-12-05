# Feature Spec: Glossary naming

**Feature Key:** GLOSS

The entity dictionary already owns the project's vocabulary. This gate makes a name that uses a word the dictionary says *not* to use a finding, so the code and the documents speak the same language.

## Requirements

- `REQ-001` (AC-014): WHEN `.sdlc/requirements/entity-dictionary.md` carries a `## Vocabulary` table, the engine SHALL parse its `Use` and `Not` columns into canonical terms and avoided words.
- `REQ-002` (AC-014): WHERE the Vocabulary table names a `Not` word, IF a function, method, class, parameter or variable name contains that word, THEN the engine SHALL report `naming-glossary` at `naming.severity`, naming the canonical term.
- `REQ-003` (AC-014): The shipped `entity-dictionary.md` template SHALL show the `## Vocabulary` table with one row per concept and one avoided word per entry.
- `REQ-004` (AC-014): WHEN `sdlc check` runs and the project has a Vocabulary table, the engine SHALL run the glossary check beside the naming gate.
- `REQ-005` (AC-014): WHERE `.sdlc/ratchet.json` records a `naming-glossary` baseline, the engine SHALL suppress findings at or below it and report a `ratchet-regression` ERROR above it.

## Requirements With No In-Code Verification
- `REQ-003`: the dictionary template ships the Vocabulary table — Markdown cannot carry an `IMPLEMENTS:` tag; verified by UT-003.

## Code Layout

| Path | Owns | Depends on |
|------|------|------------|
| `src/sdlc/checks/glossary.py` | Vocabulary parsing and the name check | stdlib |
| `src/sdlc/checks/runner.py` | Running the gate beside `naming` | `checks/glossary.py`, `checks/ratchet.py` |
| `src/sdlc/checks/ratchet.py` | Ratcheting glossary findings | stdlib |
| `src/sdlc/assets/templates/entity-dictionary.md` | The template's Vocabulary section | — |

## API Surface

| Method | Path | Request | Response | Auth |
|--------|------|---------|----------|------|
| CLI | `sdlc check` | `[--strict] [--json]` | `naming-glossary` findings at `naming.severity` | none |

## Error Handling

| Condition | Status | Body |
|-----------|--------|------|
| Dictionary missing or has no Vocabulary table | exit 0 | The gate is silently disabled |
| Dictionary unreadable | exit 0 | The gate is skipped; traceability reports the missing file |
| Avoided word in a name | exit 1 under `--strict` | The name, the word, and the canonical term |

## Correctness

- **Validation:** only words listed under `Not` are flagged; canonical terms and unrelated words are not.
- **Uniqueness:** the dictionary is the only source of vocabulary; the gate embeds no word list.
- **Idempotency:** the gate is read-only.

## Entities

See `.sdlc/requirements/entity-dictionary.md` — Entity, Vocabulary.

## Test Plan

*Test naming convention: `case_<behaviour_stated_as_a_sentence>` using `tests/harness.py`.*

### Unit Tests
| ID | Req | Test Name | Input | Expected |
|----|-----|-----------|-------|----------|
| UT-001 | REQ-001 | `case_vocabulary_table_is_parsed_into_avoided_words` | a `Use`/`Not` table with multi-word cells | each avoided word maps to its canonical term |
| UT-002 | REQ-002 | `case_glossary_flags_an_avoided_word_and_spares_the_canonical_one` | `createEpic` vs `createFeature` | one `naming-glossary` naming `Feature` |
| UT-003 | REQ-003 | `case_dictionary_template_shows_the_vocabulary_table` | the shipped template | `## Vocabulary` and a `Use`/`Not` header |
| UT-004 | REQ-004 | `case_check_runs_the_glossary_gate_when_the_table_exists` | project with a dictionary and a naming config | `naming-glossary` in `run_checks`; no table means none |
| UT-005 | REQ-005 | `case_glossary_findings_are_ratchetable` | baseline 1 then 0 for one finding | suppressed at 1; `ratchet-regression` at 0 |
| UT-006 | REQ-002 | `case_glossary_flags_classes_parameters_and_locals` | Python class `Epic`, parameter `epic_id`, local `epic` | three findings, one per name |

### Integration Tests
N/A — the gate runs inside `sdlc check`.

### End-to-End Tests
N/A — no live agent invocation.

### Property-Based Tests
N/A — no property-testing framework configured.

### Design Property Coverage
| Property | Covered By | Notes |
|----------|------------|-------|
| Validation | UT-001, UT-002 | only `Not` words are flagged |
| Uniqueness | UT-003 | one template, one table |
| Idempotency | UT-004, UT-005 | `run_checks` is read-only; the ratchet only suppresses |

### Test Data Strategy
- **Fixtures**: temporary projects with a written dictionary and one source file.
- **Synthetic data**: one canonical term and one avoided synonym per case.
- **Cleanup**: automatic temp-directory cleanup.
