# Feature Spec: Skill prompts

**Feature Key:** SKILL

The ten `skills/sdlc*/SKILL.md` files, and the conventions and templates they ship. Architecture: [ADR-001](../../docs/adr/ADR-001-chat-skills-not-a-cli.md), [ADR-007](../../docs/adr/ADR-007-assets-ship-once-and-become-project-owned.md), [ADR-008](../../docs/adr/ADR-008-rule-mapped-verdicts-and-review-independence.md), [ADR-010](../../docs/adr/ADR-010-legacy-detection-by-content.md), [ADR-011](../../docs/adr/ADR-011-single-delegation-that-cannot-edit-the-spec.md).

## Requirements

- `REQ-001` (AC-005): The skills SHALL write a file only after the user gives an explicit affirmative at the approval tier that `CONVENTIONS.md` assigns to it.
- `REQ-002` (AC-005): The `sdlc-implement` skill SHALL forbid its coding sub-agent from modifying `.sdlc/` and verify that with `git diff --name-only -- .sdlc/`.
- `REQ-003` (AC-006): WHEN `sdlc-review` starts, the skill SHALL ask whether this session wrote the implementation before reading any file.
- `REQ-004` (AC-006): IF a review runs in the session that wrote the implementation, THEN the skills SHALL cap its verdict at COMMENT.
- `REQ-005` (AC-007): The skills SHALL read the project's source and test layout instead of assuming `src/` and `tests/`.
- `REQ-006` (AC-007): The shipped `config.json` SHALL parse as JSON with every section present and tag-role enforcement on.
- `REQ-007` (AC-008): The skills SHALL state the legacy-layout rule only in `CONVENTIONS.md`, which `sdlc-init` and `sdlc-adopt` print with `sdlc rules legacy-layout`.
- `REQ-008` (AC-008): WHEN a project is on a legacy layout, the skills SHALL route it through `/sdlc-init` then `/sdlc-adopt`, with `/sdlc-adopt` completing the setup.
- `REQ-009` (AC-010): WHEN `sdlc-init` re-runs, the skill SHALL never overwrite the project's templates or `config.json`.
- `REQ-010` (AC-010): The templates SHALL ask for dates as values to obtain and contain only diagrams that parse as Mermaid.
- `REQ-011` (AC-011): Every skill SHALL have five parts: when to use and when not, step 0 `sdlc status --json`, steps, rules by `sdlc rules <topic>`, and a handoff that prints `sdlc status --next`.
- `REQ-012` (AC-004): The skills that write code SHALL get the annotation rules from `sdlc rules header-mechanics` or `sdlc rules placement-anchors`, which cover every placement hazard that broke a file.
- `REQ-013` (AC-004): The skills SHALL use `SPEC:` as the only spec header token.
- `REQ-014` (AC-004): WHERE `/sdlc-map` in maintain mode writes a checker, the skill SHALL require it to be seen failing first, at most one per run, and listed in `.sdlc/map/map.json` → `checkers`.
- `REQ-015` (AC-004): WHERE `/sdlc-map` in maintain mode writes a checker, the skill SHALL keep the planted violation in the file and expose it as `--self-test`, which passes only when the plant is caught.
- `REQ-016` (AC-005): The `sdlc-spec` skill SHALL write a new spec with `sdlc spec new` and, only after the user's affirmative, approve it with `sdlc spec approve`.
- `REQ-017` (AC-005): IF the spec named to `sdlc-implement` is a draft, THEN the skill SHALL stop and recommend `/sdlc-spec <slug>` to approve it.
- `REQ-018` (AC-018): WHEN `/sdlc` runs, the skill SHALL report the state and the one next step that `sdlc status` returns, and end with the action block that `sdlc status --next` prints.
- `REQ-019` (AC-018): The `sdlc` skill SHALL write no file and start no other skill.
- `REQ-020` (AC-018): The `sdlc` skill SHALL be the only shipped skill without `disable-model-invocation: true`.
- `REQ-021` (AC-018): WHEN a skill writes its Session handoff action block, the skill SHALL include the step that `sdlc status --next` prints.
- `REQ-022` (AC-018): The `sdlc` skill SHALL read each rules section that `sdlc status` names in `read` with `sdlc rules <anchor>`.
- `REQ-023` (AC-010): The `sdlc-spec` skill SHALL write a delta to an existing spec with `sdlc spec delta <slug>`.
- `REQ-024` (AC-004): The annotation reference SHALL document the `KEY:REQ-001..005` range and say that the `SPEC:` line is optional.
- `REQ-025` (AC-004): The `sdlc-adopt` skill SHALL write the traceability headers it adds to existing code with `sdlc tag <file> <KEY:ID>...`; `sdlc rules header-mechanics` says what to do where it refuses.
- `REQ-026` (AC-004): The `sdlc-implement` skill SHALL write the traceability headers of the code it writes with `sdlc tag <file> <KEY:ID>...`, not by hand.
- `REQ-027` (AC-005): WHEN `/sdlc-spec` starts, the skill SHALL run `sdlc status --json --feature <name>` and take the new-spec or the delta path from its `applies` field.
- `REQ-028` (AC-004): The `sdlc-map` skill SHALL have a maintain mode, named in its description, that runs `sdlc weed list`, `sdlc map check` and `sdlc ratchet update`.
- `REQ-029` (AC-013): The package SHALL retire `sdlc-quickfix` and `sdlc-tend`: neither is shipped, and no shipped skill, asset or document names either.
- `REQ-030` (AC-004): The `sdlc-adopt` skill SHALL import another tool's specs with `sdlc adopt import <kind>`, choose the next subsystem to document with `sdlc adopt survey`, and leave the approval of each imported draft to the user with `sdlc spec approve`.
- `REQ-031` (AC-004): No skill SHALL exceed 60 lines.
- `REQ-032` (AC-004): No skill SHALL open by reading a document or point at a section of one; its rules come from `sdlc rules <topic>` at the step that needs them.
- `REQ-033` (AC-004): The skills, `README.md`, `CONVENTIONS.md`, `ANNOTATION.md`, the map bundle's `MAP.md` and page templates and every `--help` text SHALL use plain words, keeping jargon only in command, file and finding names.
- `REQ-034` (AC-004): No skill SHALL name a flag that the `sdlc` command named before it on the same line does not take.
- `REQ-035` (AC-004): The skills SHALL leave the verdict tiers, the `RULE-NNN` numbering, the legacy-layout detection and the EARS form to `sdlc rules` and the CLI, and say `never by hand` about a header in one skill only.

## Requirements With No In-Code Verification
*These requirements are implemented in Markdown, which the validator never scans (ADR-004), so no file can carry their `IMPLEMENTS:` tag — the framework has no way yet to trace a requirement into a prompt. All but REQ-001 are still verified: `tests/test_skill_prompts.py` carries `COVERS:` for them, and the Test Plan below maps each one. REQ-001 depends on the host model following instructions and has no executable check at all.*

- `REQ-001`: explicit approval before writing — relies on the host model; no runtime gate exists (ADR-001).
- `REQ-002`: sub-agent may not edit `.sdlc/` — in Markdown; verified by UT-001.
- `REQ-003`: independence question first — in Markdown; verified by UT-002.
- `REQ-004`: in-session verdict capped at COMMENT — in Markdown; verified by UT-003.
- `REQ-005`: no hardcoded layout — in Markdown; verified by UT-004.
- `REQ-006`: shipped config valid — JSON cannot carry a comment; verified by UT-005.
- `REQ-007`: legacy rule stated once, printed by `sdlc rules` — in Markdown; verified by UT-006.
- `REQ-008`: legacy journey ends at `/sdlc-adopt` — in Markdown; verified by UT-007.
- `REQ-009`: templates and config never overwritten — in Markdown; verified by UT-008.
- `REQ-010`: dates and diagrams in templates — in Markdown; verified by UT-009.
- `REQ-011`: five parts per skill — in Markdown; verified by UT-010.
- `REQ-012`: annotation rules by `sdlc rules` — in Markdown; verified by UT-011.
- `REQ-013`: one header token — in Markdown; verified by UT-012.
- `REQ-014`: a written checker is proved, capped and listed — in Markdown; verified by UT-013.
- `REQ-015`: the plant is kept and re-caught by `--self-test` — in Markdown; verified by UT-014.
- `REQ-016`: specs written and approved with `sdlc spec`, approval only on the affirmative — in Markdown; verified by UT-015.
- `REQ-017`: implement stops on a draft spec — in Markdown; verified by UT-016.
- `REQ-018`: `/sdlc` reports `sdlc status` and ends with its `--next` block — in Markdown; verified by UT-017.
- `REQ-019`: `/sdlc` writes nothing and starts no skill — in Markdown; verified by UT-018.
- `REQ-020`: only `/sdlc` is model-invocable — in frontmatter; verified by UT-019.
- `REQ-021`: handoffs carry the `sdlc status --next` step — in CONVENTIONS.md; verified by UT-020.
- `REQ-022`: the router reads rules with `sdlc rules` — in Markdown; verified by UT-017.
- `REQ-023`: spec writes a delta with `sdlc spec delta` — in Markdown; verified by UT-021.
- `REQ-024`: ANNOTATION.md documents ranges and an optional `SPEC:` line — in Markdown; verified by UT-022.
- `REQ-025`: adopt tags code with `sdlc tag` — in Markdown; verified by UT-023.
- `REQ-026`: implement tags code with `sdlc tag` — in Markdown; verified by UT-024.
- `REQ-027`: spec starts from `sdlc status --feature` — in Markdown; verified by UT-025.
- `REQ-028`: map has a maintain mode — in Markdown; verified by UT-026.
- `REQ-029`: the two skills are retired and unnamed — in the package files; verified by UT-027.
- `REQ-030`: adopt imports and surveys with the verbs — in Markdown; verified by UT-028.
- `REQ-031`: skills stay within 60 lines — in Markdown; verified by UT-029.
- `REQ-032`: no skill pre-loads a document — in Markdown; verified by UT-030.
- `REQ-033`: plain words — in Markdown, the map bundle and help text; verified by UT-031.
- `REQ-034`: a skill names only flags the CLI has — in Markdown; verified by UT-032.
- `REQ-035`: no skill restates a rule the CLI prints — in Markdown; verified by UT-033.

## API Surface

| Method | Path | Request | Response | Auth |
|--------|------|---------|----------|------|
| Slash command | `/sdlc-init`, `/sdlc-plan`, `/sdlc-spec <feature>`, `/sdlc-implement <feature>`, `/sdlc-review <feature>`, `/sdlc-adopt`, `/sdlc-map` | free-text argument, interview answers, approvals | files under `.sdlc/` and the project's source and tests, then an action block | the user's approval per tier |

## Error Handling

| Condition | Status | Body |
|-----------|--------|------|
| Required input missing (no scaffolding, no spec, no brief) | stop | names the skill to run first |
| Retry cap reached (`sdlc-implement`, a delta in `sdlc-spec`) | stop | what failed, what was tried |

## Correctness

- **Validation:** every skill checks its required inputs exist before generating, and runs the validator before handing off.

## Entities

See `.sdlc/requirements/entity-dictionary.md` — the skills create every entity in it.

## Test Plan

*Test naming convention: `case_<behaviour_stated_as_a_sentence>` in `tests/test_skill_prompts.py` — static checks over the prompt text, not behaviour.*

### Unit Tests
| ID | Req | Test Name | Input | Expected |
|----|-----|-----------|-------|----------|
| UT-001 | REQ-002 | `case_implement_forbids_editing_the_spec` | `sdlc-implement/SKILL.md` | prohibition and `git diff` check present |
| UT-002 | REQ-003 | `case_review_asks_for_independence_confirmation` | `sdlc-review/SKILL.md` | question names every contamination source |
| UT-003 | REQ-004 | `case_review_caps_verdict_without_fresh_context`, `case_review_handoffs_reference_the_rule` | review, implement, spec skills; report template | cap stated; handoffs reference the rule |
| UT-004 | REQ-005 | `case_no_skill_hardcodes_the_source_or_test_layout` | every skill | no bare `src/`/`tests/` outside examples |
| UT-005 | REQ-006 | `case_shipped_config_is_valid_json` | `assets/config.json` | parses; gate on |
| UT-006 | REQ-007 | `case_legacy_detection_rule_lives_in_one_place` | CONVENTIONS, init, adopt | one copy, two `sdlc rules legacy-layout` calls |
| UT-007 | REQ-008 | `case_adopt_is_the_last_command_of_the_legacy_journey` | init, adopt, README | no second `/sdlc-init` |
| UT-008 | REQ-009 | `case_init_never_overwrites_project_owned_files` | `sdlc-init/SKILL.md` | "Never overwrite" rows present |
| UT-009 | REQ-010 | `case_templates_ask_for_a_date_not_a_date_format`, `case_template_diagrams_parse_as_mermaid` | templates | no date formats; no unparseable placeholders |
| UT-010 | REQ-011 | `case_every_skill_takes_the_five_parts`, `case_every_transition_is_an_action_block` | every skill | five parts present; the handoff prints `sdlc status --next` |
| UT-011 | REQ-012 | `case_writing_skills_get_the_annotation_rules_from_the_cli`, `case_annotation_covers_every_hazard_that_broke_a_file` | writing skills; ANNOTATION.md | `sdlc rules` topic named and hazards present |
| UT-012 | REQ-013 | `case_no_skill_still_says_generated_from_spec` | every skill | old token absent |
| UT-013 | REQ-014 | `case_a_written_checker_is_proved_by_making_it_fail` | `sdlc-map` | proof by failure, the cap, and the `checkers` listing all present |
| UT-014 | REQ-015 | `case_a_generated_checker_carries_its_own_plant` | `sdlc-map` | the plant is kept, `--self-test` is specified, and every run re-runs it |
| UT-015 | REQ-016 | `case_spec_skill_writes_a_draft_and_approves_on_the_affirmative` | `sdlc-spec` | runs `sdlc spec new` and `sdlc spec approve`; approves only after the affirmative; no "expect trace errors" |
| UT-016 | REQ-017 | `case_implement_skill_stops_on_a_draft_spec` | `sdlc-implement` | stops on a draft and recommends `/sdlc-spec <slug>` |
| UT-017 | REQ-018, REQ-022 | `case_router_skill_reads_status_and_names_one_step` | `sdlc` | runs `sdlc status --json`, ends with `sdlc status --next`, says "tests not run", reads rules with `sdlc rules` |
| UT-018 | REQ-019 | `case_router_skill_writes_nothing_and_starts_no_skill` | `sdlc` | states it never writes or starts a skill; names no writing command |
| UT-019 | REQ-020 | `case_only_the_router_skill_is_model_invocable` | every skill | only `sdlc` lacks `disable-model-invocation: true` |
| UT-020 | REQ-021 | `case_handoff_starts_from_the_status_next_step` | `CONVENTIONS.md` | § Session handoff names `sdlc status --next` |
| UT-021 | REQ-023 | `case_spec_skill_writes_its_delta_with_the_verb` | `sdlc-spec` | runs `sdlc spec delta <slug>`; no hand-made timestamp; promotes with `sdlc promote` |
| UT-022 | REQ-024 | `case_annotation_documents_ranges_and_an_optional_spec_line` | `ANNOTATION.md` | a `..` range example; `SPEC:` called optional |
| UT-023 | REQ-025 | `case_adopt_skill_tags_code_with_the_verb` | `sdlc-adopt` | step 7 names `sdlc tag <file> <KEY:ID>...`; its Rules name `sdlc rules header-mechanics`; no instruction to emit the header lines |
| UT-024 | REQ-026 | `case_implement_skill_tags_code_with_the_verb` | `sdlc-implement` | the direct-execution fallback names `sdlc tag <file> <KEY:ID>...` and `never by hand` |
| UT-025 | REQ-027 | `case_spec_skill_starts_from_the_feature_status` | `sdlc-spec` | the first step runs `sdlc status --json --feature` and reads `applies` |
| UT-026 | REQ-028 | `case_map_skill_has_a_maintain_mode` | `sdlc-map` | a `## Maintain` section runs `sdlc weed list`, `sdlc map check` and `sdlc ratchet update`; the description names it |
| UT-027 | REQ-029 | `case_no_shipped_text_names_a_retired_skill` | skills, assets, README, AGENTS.md, architecture | neither skill directory exists and neither name appears |
| UT-028 | REQ-030 | `case_adopt_skill_imports_foreign_specs_and_picks_subsystems_with_the_verbs` | `sdlc-adopt` | Mode B names `sdlc adopt survey`, `sdlc adopt import` with `--dry-run`, and `sdlc spec approve`, and says `Never write` an imported spec by hand |
| UT-029 | REQ-031 | `case_skills_stay_concise_and_route_to_cli` | every skill | at most 60 lines; each names its `sdlc` command |
| UT-030 | REQ-032 | `case_no_skill_pre_loads_a_document` | every skill | no read before step 0, no `§` pointer |
| UT-031 | REQ-033 | `case_skills_docs_and_help_use_plain_words` | skills, README, CONVENTIONS.md, ANNOTATION.md, the map bundle, every `--help` | no jargon outside backticks; only CONVENTIONS and ANNOTATION headings (anchors) are exempt |
| UT-032 | REQ-034 | `case_no_skill_names_a_flag_the_cli_lacks` | every skill | each `--flag` is one of the `sdlc` command named before it on the line |
| UT-033 | REQ-035 | `case_no_skill_restates_a_rule_that_lives_elsewhere` | every skill | no verdict tiers, `RULE-NNN`, `directory name` or `one SHALL`; `never by hand` in one skill |

### Integration Tests
N/A — behaviour is graded by the golden evals in `evals/golden/`, not by CI.

### End-to-End Tests
N/A — see test-strategy.md, Known gap.

### Property-Based Tests
N/A — no property-testing framework configured.

### Design Property Coverage
| Property | Covered By | Notes |
|----------|------------|-------|
| Validation | UT-004, UT-008 | static only |

### Test Data Strategy
- **Fixtures**: the real skill, template and convention files in this repository.
- **Synthetic data**: none.
- **Cleanup**: none — read-only.
