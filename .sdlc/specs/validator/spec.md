# Feature Spec: Traceability validator

**Feature Key:** VAL

`src/sdlc/traceability/` — the traceability engine inside the installed package, exposed as `sdlc validate` and included in `sdlc check`. Nothing is copied into a project ([ADR-014](../../docs/adr/ADR-014-one-installed-engine.md)). Architecture: [ADR-002](../../docs/adr/ADR-002-traceability-lives-in-the-code.md), [ADR-004](../../docs/adr/ADR-004-tags-count-only-in-real-comments-in-the-right-file.md).

## Requirements

- `REQ-001` (AC-001): IF an active, non-exempt requirement of a non-draft spec has no `IMPLEMENTS:` tag in a source file, THEN the validator SHALL report a `trace-code` ERROR.
- `REQ-002` (AC-001): IF an active, non-exempt requirement of a non-draft spec has no `COVERS:` tag in a test file, THEN the validator SHALL report a `trace-test` ERROR.
- `REQ-003` (AC-001): WHERE a requirement is listed under the exemption heading for its kind, the validator SHALL exempt it from `trace-code` and `trace-test` and report it as `outside-code` INFO.
- `REQ-004` (AC-001): IF `--feature` names a slug that has no spec, THEN the validator SHALL report an `unknown-feature` ERROR.
- `REQ-005` (AC-001): The validator SHALL exit with 2 when any ERROR is reported, with 1 when WARNINGs are reported under `--strict`, and with 0 otherwise.
- `REQ-006` (AC-001): WHILE tag-role enforcement is relaxed, the validator SHALL count a misplaced tag, report it as a WARNING, and report `gate-relaxed` as a WARNING.
- `REQ-007` (AC-002): IF a tag references a Feature Key or an ID that no spec defines as active, THEN the validator SHALL report a `dangling-tag` ERROR.
- `REQ-008` (AC-002): IF two specs declare the same Feature Key, or a spec has no usable Feature Key, THEN the validator SHALL report a `key-unique` or `feature-key` ERROR.
- `REQ-009` (AC-002): IF an ID is defined as active twice under one heading, or is both removed and active, THEN the validator SHALL report a `dup-id` or `recycled-id` ERROR.
- `REQ-010` (AC-003): IF a requirement cites an AC that the problem brief does not define, THEN the validator SHALL report an `ac-citation` ERROR.
- `REQ-011` (AC-003): WHEN the whole project is validated, the validator SHALL report each brief AC that no active requirement cites as `ac-uncited` INFO.
- `REQ-012` (AC-004): The validator SHALL count a tag only when the tag opens a real comment in the comment syntax of the file's extension.
- `REQ-013` (AC-004): The validator SHALL skip documentation, prose and data files when scanning for tags.
- `REQ-014` (AC-004): IF an `IMPLEMENTS:` tag sits in a test file or a `COVERS:` tag sits in a source file, THEN the validator SHALL report a `tag-role` ERROR and not count the tag.
- `REQ-015` (AC-007): The validator SHALL classify a file as a test by path component, path fragment or filename stem, and never by substring.
- `REQ-016` (AC-007): WHERE `.sdlc/config.json` declares layout, heading, comment or scan settings, the validator SHALL extend its defaults with them.
- `REQ-017` (AC-007): IF `.sdlc/config.json` is malformed, THEN the validator SHALL report a `config` ERROR naming the key.
- `REQ-018` (AC-008): WHEN an SDLC artifact sits at a legacy path, detected by exact file name or by content, the validator SHALL report `legacy-layout` WARNING.
- `REQ-019` (AC-009): IF a requirement is not canonical uppercase EARS or contains an unverifiable term, THEN the validator SHALL report an `ears` WARNING.
- `REQ-020` (AC-001): IF a spec has no test plan, a plan row cites a removed or undefined ID, a planned test id of a non-draft spec is covered by no test file, or two plan rows carry the same ID, THEN the validator SHALL report the matching `missing-test-plan`, `plan-stale-row`, `plan-unknown-row`, `plan-test-uncovered` or `duplicate-id` finding, the last as an ERROR at the spec file and the line of the second row.
- `REQ-021` (AC-001): IF a scanned file is skipped, or a spec or brief has an unclosed code fence, THEN the validator SHALL report `skipped-file` or `unclosed-fence`.
- `REQ-022` (AC-007): WHERE `.sdlc/config.json` declares `layout.docs_root`, the validator SHALL treat that directory as the canonical home of the steering documents and their ADRs.
- `REQ-023` (AC-007): IF a declared `layout.docs_root` is absolute, contains `..`, or names no directory, THEN the validator SHALL report a `config` ERROR.
- `REQ-024` (AC-001): IF a test file carries a `COVERS:` header and switches a test off, THEN the validator SHALL report a `skipped-cover` warning naming the marker without withdrawing the coverage.
- `REQ-025` (AC-007): The validator SHALL ship `*.egg-info/*` and `*.dist-info/*` as default generated globs, so a package build artifact left in the tree is never scanned as the project's source.
- `REQ-026` (AC-001): The validator SHALL read planned test IDs only from the first column of the table rows under the test-plan heading.
- `REQ-027` (AC-002): The validator SHALL read an NFR ID only from the first column of the table rows under `## Non-Functional Requirements` or from a list line under an outside-code heading.
- `REQ-028` (AC-004): The validator SHALL read every ID of the shape prefix, hyphen, optional capital letter and digits (`REQ-001`, `E2E-A001`) in a tag and in a test-plan row.
- `REQ-029` (AC-004): WHEN a tag line ends in a comma, the validator SHALL read the IDs on each directly following comment line.
- `REQ-030` (AC-004): IF a tag line ends in a comma and the next line is not a comment holding only IDs and commas, THEN the validator SHALL report a `tag-continuation` ERROR.
- `REQ-031` (AC-004): The validator SHALL read `KEY:REQ-001..005` in an `IMPLEMENTS:` or `COVERS:` tag as every ID from the first to the last, inclusive.
- `REQ-032` (AC-004): IF a tag range ends below its start, ends in anything but digits, or spans more than 1000 IDs, THEN the validator SHALL report a `tag-range` ERROR at the tag's file and line.
- `REQ-033` (AC-004): The validator SHALL apply the dangling-tag and coverage checks to each ID of a range as to a listed ID.
- `REQ-034` (AC-004): The validator SHALL trace a file that carries `IMPLEMENTS:` or `COVERS:` and no `SPEC:` line exactly as it traces one that carries the line.
- `REQ-035` (AC-004): IF a tag range is invalid, THEN the validator SHALL count none of its IDs and report only the `tag-range` finding for it.
- `REQ-036` (AC-001): The validator SHALL read a range in a test-plan `Req` cell as each requirement ID it spans.

## Requirements With No In-Code Verification
*No source file implements this requirement: the engine never reads the `SPEC:` line, so nothing carries an `IMPLEMENTS:` tag for it. It is verified by UT-033.*

- `REQ-034`: tracing ignores the `SPEC:` line — nothing reads it; verified by UT-033.

## Non-Functional Requirements

| ID | Requirement | Target | Validated By |
|----|-------------|--------|--------------|
| NFR-001 | Runs on Python 3.8+ using only the standard library | no third-party import | test suite run on Python 3.8 with nothing installed |

## API Surface

| Method | Path | Request | Response | Auth |
|--------|------|---------|----------|------|
| CLI | `sdlc validate` | `[--root DIR] [--feature SLUG] [--strict] [--json] [--verbose] [--exclude GLOB]... [--relax-tag-roles]` | Findings as text, or `{"summary": {...}, "findings": [{severity, check, message, location}]}` with `--json` | none |

## Error Handling

| Condition | Status | Body |
|-----------|--------|------|
| Any ERROR | exit 2 | findings, most severe first, then `N errors, M warnings, K info` |
| WARNINGs under `--strict` | exit 1 | same |
| Clean | exit 0 | same |

## Correctness

- **Uniqueness:** a Feature Key identifies exactly one spec, and an active ID is defined once per feature; violations are ERRORs, never silently merged.
- **Validation:** every value read from `.sdlc/config.json` is type-checked; an unusable value is an ERROR naming the key, never a silent fallback to defaults.

## Entities

See `.sdlc/requirements/entity-dictionary.md` — Feature (slug, feature_key), Requirement (id, status, exemption), PlannedTest (id, requirement_id), Tag (kind, target_id, file_path), AcceptanceCriterion (id).

## Test Plan

*Test naming convention: `case_<behaviour_stated_as_a_sentence>` in `tests/test_sdlc_validate.py` (see `.sdlc/docs/test-strategy.md`).*

### Unit Tests
| ID | Req | Test Name | Input | Expected |
|----|-----|-----------|-------|----------|
| UT-001 | REQ-001 | `case_implements_in_a_test_file_does_not_satisfy_code_coverage`, `case_requirement_mentioning_a_removed_thing_stays_active` | IMPLEMENTS only in a test file | `trace-code` |
| UT-002 | REQ-002 | `case_a_file_cannot_implement_and_cover_itself` | one file with both headers | `trace-test` |
| UT-003 | REQ-003 | `case_nfr_validated_by_infra_is_exempt`, `case_functional_requirement_without_in_code_verification_is_exempt`, `case_requirement_under_the_nfr_heading_warns_and_does_not_exempt`, `case_nfr_row_wording_alone_does_not_exempt` | exemption headings and a "Validated By" cell | exempt only under the right heading |
| UT-004 | REQ-004 | `case_unknown_feature_slug_errors` | `--feature user-mgmtt` | `unknown-feature` |
| UT-005 | REQ-005 | `case_exit_code_reflects_the_worst_finding` | untraced, warning-only, clean trees | exit 2 / 1 under `--strict` / 0 |
| UT-006 | REQ-006 | `case_relaxed_gate_counts_a_misplaced_tag_and_says_so`, `case_bad_gate_value_is_reported` | `--relax-tag-roles`; non-boolean gate | tag counts + `gate-relaxed`; `config` ERROR |
| UT-007 | REQ-007 | `case_unkeyed_tag_warns`, `case_genuinely_removed_requirement_is_retired` | unkeyed tag; tag on a removed ID | `unkeyed-tag`; `dangling-tag` |
| UT-008 | REQ-008 | `case_duplicate_feature_key_errors`, `case_slug_that_cannot_make_a_key_errors` | two specs one key; slug `2fa` | `key-unique`; `feature-key` |
| UT-009 | REQ-009 | `case_prose_mentioning_a_requirement_id_is_not_a_definition`, `case_fenced_example_in_a_spec_is_not_a_definition` | prose and fenced mentions | no false `dup-id` / `recycled-id` |
| UT-010 | REQ-010 | `case_unknown_ac_citation_errors`, `case_ac_citation_without_a_colon_is_checked` | citation of an undefined AC | `ac-citation` |
| UT-011 | REQ-011 | `case_acceptance_criterion_no_requirement_cites_is_reported` | uncited and removed-only-cited ACs | `ac-uncited` INFO, silent under `--feature` |
| UT-012 | REQ-012 | `case_tag_in_a_string_literal_is_not_a_tag`, `case_negated_mention_of_implements_is_not_a_tag`, `case_header_inside_a_python_docstring_does_not_count`, `case_apostrophe_inside_a_string_does_not_hide_the_comment` | tags in strings, prose, docstrings | only real comments count |
| UT-013 | REQ-013 | `case_markdown_examples_are_not_tags`, `case_tag_in_a_plain_text_file_is_not_a_tag` | tags in `.md` / `.txt` | not counted |
| UT-014 | REQ-014 | `case_covers_in_a_source_file_names_where_the_tag_actually_is` | COVERS in a source file | `tag-role`, path named in `trace-test` |
| UT-015 | REQ-015 | `case_colocated_go_test_is_classified_as_a_test`, `case_maven_layout_is_classified_correctly`, `case_browser_suite_is_classified_as_a_test`, `case_terraform_native_test_is_classified_as_a_test` | common layouts | classified as test |
| UT-016 | REQ-016 | `case_config_source_override_reclassifies_a_path`, `case_localised_heading_declared_in_config_resolves`, `case_generated_and_vendored_globs_are_accepted_and_skipped` | config overrides | defaults extended |
| UT-017 | REQ-017 | `case_malformed_config_is_reported_not_ignored` | invalid JSON | `config` ERROR |
| UT-018 | REQ-018 | `case_legacy_steering_documents_are_detected`, `case_ordinary_docs_architecture_is_not_legacy` | legacy files; plain `docs/architecture.md` | `legacy-layout` WARNING only for the former |
| UT-019 | REQ-019 | `case_lowercase_shall_is_flagged`, `case_vague_requirement_term_is_flagged`, `case_compound_requirement_is_flagged`, `case_canonical_ears_is_not_flagged_as_deprecated`, `case_apostrophes_do_not_hide_a_shall` | EARS variants; two possessives around a SHALL are not quoted copy | `ears` WARNING only for non-canonical |
| UT-020 | REQ-020 | `case_missing_test_plan_warns`, `case_planned_test_that_nothing_covers_warns`, `case_test_plan_row_for_a_removed_requirement_errors`, `case_duplicate_test_plan_id_errors` | plan gaps | matching `plan-*` finding |
| UT-021 | REQ-021 | `case_oversized_file_skip_is_reported`, `case_unclosed_fence_in_a_spec_is_reported` | oversized file; unclosed fence | `skipped-file`; `unclosed-fence` |
| UT-022 | REQ-022, REQ-023 | `case_declared_docs_root_is_the_canonical_target`, `case_docs_root_outside_the_project_is_rejected` | `layout.docs_root` set to `_docs`, then to `../outside`, `/abs/docs`, `docs/../elsewhere` and blanks | no `legacy-layout` for documents already at `_docs`; `config` ERROR for each refused root |
| UT-023 | REQ-024 | `case_a_skipped_test_still_carries_its_covers_and_says_so`, `case_a_deliberate_skip_can_say_so_on_its_own_line` | a test file with a module-level `pytestmark` skip; the same line carrying the escape | `skipped-cover` naming line 3 and REQ-001, coverage still counted; no finding with the escape |
| UT-024 | REQ-025 | `case_a_package_build_artifact_is_not_scanned_as_source`, `case_vendored_and_third_party_directories_are_skipped_by_default` | `src/demo.egg-info/PKG-INFO` and `vendor/` / `third_party/` / `.terraform/` / `.vscode/` carrying tags and oversized files | no finding whose location is the artifact or skipped directory; gate clean |
| UT-025 | REQ-026 | `case_prose_under_the_test_plan_is_not_read_as_ids` | a retirement note naming `UT-048`–`UT-052` above the plan table | no `plan-test-uncovered` for either ID |
| UT-026 | REQ-027 | `case_prose_under_the_nfr_heading_is_not_an_nfr_definition` | prose mentioning an NFR ID under the NFR heading | no NFR definition, no trace finding for it |
| UT-027 | REQ-028 | `case_letter_and_number_tag_id_is_read`, `case_letter_and_number_test_plan_id_is_checked` | `E2E-A001` in a tag and in a plan row | the tag counts; an uncovered row warns |
| UT-028 | REQ-029 | `case_wrapped_tag_counts_every_id` | `# COVERS: X:REQ-001,` then `#   X:UT-001` | both IDs covered |
| UT-029 | REQ-030 | `case_unreadable_continuation_is_an_error` | a comma-ended tag followed by prose | `tag-continuation` ERROR at the second line |
| UT-030 | REQ-031 | `case_a_range_stands_for_every_id_it_spans`, `case_a_range_may_wrap_like_a_list` | `X:REQ-001..003` in `IMPLEMENTS:`/`COVERS:`, also across a wrapped line | the three IDs count; no finding |
| UT-031 | REQ-032 | `case_a_bad_range_is_a_tag_range_error_at_its_line` | `REQ-003..001`, `REQ-001..UT-003`, `REQ-001..`, `REQ-001..5000` | one `tag-range` ERROR at the tag line, whose fix shows the grammar |
| UT-032 | REQ-033 | `case_every_id_in_a_range_is_checked` | a range over an undefined ID and a gap in coverage | `dangling-tag` per undefined ID; `trace-code` for the uncovered one |
| UT-033 | REQ-034 | `case_a_file_without_a_spec_line_traces_like_one_with_it` | the same tags with and without a `SPEC:` line | identical findings |
| UT-034 | REQ-035 | `case_an_invalid_range_reports_only_the_tag_range` | `REQ-005..004` over an undefined start | one `tag-range`, no `dangling-tag` |
| UT-035 | REQ-036 | `case_a_range_in_a_test_plan_req_cell_covers_each_requirement` | `\| UT-001 \| REQ-001..003 \|` | no `plan-coverage` warning |

### Integration Tests
N/A — the validator is a single file; every case above runs it end to end over a temporary project tree.

### End-to-End Tests
N/A — covered by the traceability gate over this repository in `bin/test.sh`.

### Property-Based Tests
N/A — no property-testing framework configured.

### Design Property Coverage
| Property | Covered By | Notes |
|----------|------------|-------|
| Uniqueness | UT-008, UT-009 | |
| Validation | UT-006, UT-017 | |

### Test Data Strategy
- **Fixtures**: built per case in a temporary directory by `get_findings` / `write_spec` in the test file.
- **Synthetic data**: a one-feature `user-mgmt` project with key `USERMGMT`.
- **Cleanup**: `shutil.rmtree` in a `finally` block.
