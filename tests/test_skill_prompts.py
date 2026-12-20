#!/usr/bin/env python3
"""Static invariants over the skill prompts and templates."""

# SPEC: .sdlc/specs/skill-prompts/spec.md
# COVERS: SKILL:REQ-002, SKILL:REQ-003, SKILL:REQ-004, SKILL:REQ-005, SKILL:REQ-006, SKILL:REQ-007, SKILL:REQ-008, SKILL:REQ-009, SKILL:REQ-010, SKILL:REQ-011, SKILL:REQ-012, SKILL:REQ-013, SKILL:REQ-014, SKILL:REQ-015, SKILL:UT-001, SKILL:UT-002, SKILL:UT-003, SKILL:UT-004, SKILL:UT-005, SKILL:UT-006, SKILL:UT-007, SKILL:UT-008, SKILL:UT-009, SKILL:UT-010, SKILL:UT-011, SKILL:UT-012, SKILL:UT-013, SKILL:UT-014,
#   SKILL:REQ-016, SKILL:REQ-017, SKILL:UT-015, SKILL:UT-016,
#   SKILL:REQ-018, SKILL:REQ-019, SKILL:REQ-020, SKILL:UT-017, SKILL:UT-018, SKILL:UT-019,
#   SKILL:REQ-021, SKILL:REQ-022, SKILL:UT-020,
#   SKILL:REQ-023, SKILL:UT-021,
#   SKILL:REQ-024, SKILL:UT-022,
#   SKILL:REQ-025, SKILL:REQ-026, SKILL:UT-023, SKILL:UT-024,
#   SKILL:REQ-027, SKILL:REQ-028, SKILL:REQ-029, SKILL:UT-025, SKILL:UT-026,
#   SKILL:REQ-030, SKILL:UT-027, SKILL:UT-028

import json
import os
import re
import sys

from harness import run_cases

REPOSITORY_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SKILLS_DIRECTORY = os.path.join(REPOSITORY_ROOT, "src", "sdlc", "skills")
ASSETS_DIRECTORY = os.path.join(REPOSITORY_ROOT, "src", "sdlc", "assets")
TEMPLATES_DIRECTORY = os.path.join(ASSETS_DIRECTORY, "templates")

WRITING_SKILL_NAMES = ("sdlc-implement", "sdlc-spec", "sdlc-adopt")
RETIRED_SKILL_NAMES = ("sdlc-quickfix", "sdlc-tend")
LAYOUT_PATH_PATTERN = re.compile(r"(?<![\w./`])(?:src|tests)/")
CODE_FENCE_PATTERN = re.compile(r"^\s*```")


def case_no_skill_hardcodes_the_source_or_test_layout():
    """No skill assumes `src/` or `tests/` outside fenced examples."""
    offenders = []
    for _, path in get_skill_paths():
        for line_number, line in get_unfenced_lines(read_text(path)):
            if "<!-- layout-ok -->" in line:
                continue
            if LAYOUT_PATH_PATTERN.search(line):
                offenders.append(
                    "%s:%d" % (os.path.relpath(path, REPOSITORY_ROOT), line_number)
                )
    assert not offenders, "hardcoded src/ or tests/: %s" % ", ".join(offenders)


def case_implement_forbids_editing_the_spec():
    """`sdlc-implement` forbids modifying `.sdlc/` and verifies with `git diff`."""
    text = read_text(get_skill_path("sdlc-implement"))
    assert re.search(r"Do NOT modify[^\n]{0,120}\.sdlc", text)
    assert "git diff --name-only -- .sdlc/" in text


def case_no_skill_still_says_generated_from_spec():
    """Only the `SPEC:` token is used across skills."""
    offenders = [
        os.path.relpath(path, REPOSITORY_ROOT)
        for _, path in get_skill_paths()
        if "GENERATED FROM SPEC" in read_text(path)
    ]
    assert not offenders, "retired header token found: %s" % ", ".join(offenders)


def case_every_transition_is_an_action_block():
    """Every skill hands off with `sdlc status --next` and avoids prose `To continue:`."""
    assert "Session handoff" in read_text(
        os.path.join(ASSETS_DIRECTORY, "CONVENTIONS.md")
    )
    offenders = []
    for skill_name, path in get_skill_paths():
        text = read_text(path)
        if "sdlc status --next" not in get_section(text, "## Handoff"):
            offenders.append("%s: Handoff lacks `sdlc status --next`" % skill_name)
        if "To continue:" in text:
            offenders.append("%s uses prose 'To continue:'" % skill_name)
    assert not offenders, "; ".join(offenders)


def case_legacy_detection_rule_lives_in_one_place():
    """Legacy detection lives only in CONVENTIONS.md; init and adopt run `sdlc rules` for it."""
    conventions = read_text(os.path.join(ASSETS_DIRECTORY, "CONVENTIONS.md"))
    assert re.search(r"^## Legacy layout", conventions, re.M)
    assert "On its own it is not evidence" in conventions
    for skill_name in ("sdlc-init", "sdlc-adopt"):
        text = read_text(get_skill_path(skill_name))
        assert "sdlc rules legacy-layout" in text
        assert "Conclusive markers:" not in text


def case_adopt_is_the_last_command_of_the_legacy_journey():
    """Legacy journey runs `/sdlc-init` then `/sdlc-adopt`, never a second `/sdlc-init`."""
    init_text = read_text(get_skill_path("sdlc-init"))
    adopt_text = read_text(get_skill_path("sdlc-adopt"))
    handoff = get_section(init_text, "## Handoff")
    assert "/sdlc-adopt" in handoff and "never `/sdlc-init` again" in handoff
    step_zero = [
        line
        for line in init_text.splitlines()
        if line.startswith("0. Run `sdlc status")
    ]
    assert len(step_zero) == 1 and "parallel tree" in step_zero[0]
    assert "already under `.sdlc/`" in step_zero[0]
    assert "finish setup" in adopt_text and ".sdlc/rules.md" in adopt_text
    assert "`/sdlc-init` steps 3" in adopt_text, "setup is init's steps, not restated"
    assert "rules.md" in adopt_text.split("---")[1]
    for label, text in (
        ("sdlc-adopt", adopt_text),
        ("README.md", read_text("README.md")),
    ):
        assert (
            "fills a structure" not in text and "does not create one" not in text
        ), label


def case_a_written_checker_is_proved_by_making_it_fail():
    """`sdlc-map` maintain mode requires proof by failure, one-per-run cap, and `map.json` listing."""
    text = read_text(get_skill_path("sdlc-map"))
    for marker in (
        "never been seen failing",
        "planted violation",
        "at most one per run",
        "`checkers`",
        "map.json",
    ):
        assert marker in text, "sdlc-map missing: %s" % marker


def case_a_generated_checker_carries_its_own_plant():
    """`sdlc-map` maintain mode keeps a planted violation and verifies both directions with `--self-test`."""
    text = read_text(get_skill_path("sdlc-map"))
    for marker in (
        "planted violation",
        "--self-test",
        "def violations(root",
        "Prove both directions",
    ):
        assert marker in text, "sdlc-map missing: %s" % marker


def case_writing_skills_get_the_annotation_rules_from_the_cli():
    """Every skill that writes headers names an annotation topic for `sdlc rules`."""
    for skill_name in WRITING_SKILL_NAMES:
        rules = get_section(read_text(get_skill_path(skill_name)), "## Rules")
        assert re.search(
            r"sdlc rules (header-mechanics|placement-anchors)", rules
        ), skill_name


def case_templates_ask_for_a_date_not_a_date_format():
    """Templates ask for `{{TODAY}}`, not `{{YYYY-MM-DD}}`."""
    offenders = [
        name
        for name, path in get_template_paths()
        if re.search(r"\{\{YYYY-MM-DD", read_text(path))
    ]
    assert not offenders, offenders


def case_shipped_config_is_valid_json():
    """Shipped `config.json` parses cleanly with tag-role enforcement enabled."""
    with open(
        os.path.join(ASSETS_DIRECTORY, "config.json"), encoding="utf-8"
    ) as handle:
        config = json.load(handle)
    for section in ("layout", "headings", "comments", "gate", "scan"):
        assert section in config, section
    assert config["gate"]["enforce_tag_roles"] is True


def case_skill_descriptions_are_quoted_yaml_scalars():
    """Every description is one double-quoted scalar, so `: ` stays text for any YAML loader."""
    offenders = []
    for skill_name, path in get_skill_paths():
        lines = read_text(path).splitlines()
        if not lines or lines[0].rstrip() != "---":
            offenders.append("%s: no frontmatter" % skill_name)
            continue
        if "---" not in lines[1:]:
            offenders.append("%s: frontmatter never closes" % skill_name)
            continue
        fields = {}
        for line in lines[1 : lines.index("---", 1)]:
            key, separator, value = line.partition(": ")
            if not separator:
                offenders.append("%s: %r is not `key: value`" % (skill_name, line))
                continue
            fields[key] = value
        if fields.get("name") != skill_name:
            offenders.append("%s: name is %r" % (skill_name, fields.get("name")))
        description = fields.get("description", "")
        try:
            parsed_description = json.loads(description)
        except ValueError:
            parsed_description = None
        if not isinstance(parsed_description, str) or not parsed_description.strip():
            offenders.append(
                "%s: description must be a non-empty double-quoted scalar; an "
                "unquoted `: ` in prose is YAML mapping syntax and breaks "
                "SKILL.md loaders" % skill_name
            )
    assert not offenders, "; ".join(offenders)


def case_annotation_covers_every_hazard_that_broke_a_file():
    """`ANNOTATION.md` documents every placement hazard that broke real files."""
    text = read_text(os.path.join(ASSETS_DIRECTORY, "ANNOTATION.md"))
    for hazard in (
        "shebang",
        "PEP 263",
        "<?php",
        "prolog",
        "docstring",
        "generated",
        "Makefile",
    ):
        assert hazard in text, hazard
    assert re.search(r"`\.css`|\.css", text) and "not a CSS comment" in text


def case_review_asks_for_independence_confirmation():
    """`sdlc-review` checks independence across all contamination sources."""
    text = read_text(get_skill_path("sdlc-review"))
    for marker in (
        "Independence gate",
        "this session",
        "/sdlc-implement",
        "/sdlc-spec",
        "/sdlc-adopt",
    ):
        assert marker in text, marker


def case_review_caps_verdict_without_fresh_context():
    """Contaminated review caps verdict at COMMENT; template records Review Context."""
    assert "cap the verdict at COMMENT" in read_text(get_skill_path("sdlc-review"))
    assert "## Review Context" in read_text(
        os.path.join(TEMPLATES_DIRECTORY, "review-report.md")
    )
    assert re.search(
        r"^## Review independence",
        read_text(os.path.join(ASSETS_DIRECTORY, "CONVENTIONS.md")),
        re.M,
    )


def case_review_handoffs_reference_the_rule():
    """Implement and spec skills run `sdlc rules review-independence`."""
    for skill_name in ("sdlc-implement", "sdlc-spec"):
        assert "sdlc rules review-independence" in read_text(
            get_skill_path(skill_name)
        ), skill_name


def case_template_diagrams_parse_as_mermaid():
    """Template Mermaid blocks place `{{placeholders}}` only inside quoted labels or after `:`."""
    offenders = []
    for name, path in get_template_paths():
        for block in re.findall(r"```mermaid\n(.*?)```", read_text(path), re.S):
            for line in block.splitlines():
                structural = re.sub(r'"[^"]*"', "", line).split(":", 1)[0]
                if "{{" in structural:
                    offenders.append("%s: %s" % (name, line.strip()))
    assert not offenders, offenders


def case_init_never_overwrites_project_owned_files():
    """`sdlc-init` says a re-run never overwrites the templates or `config.json`."""
    text = read_text(get_skill_path("sdlc-init"))
    assert "never overwrites `templates/*.md` or `config.json`" in text


def case_spec_skill_writes_a_draft_and_approves_on_the_affirmative():
    """`sdlc-spec` writes with `sdlc spec new`, approves only on the user's yes."""
    text = read_text(get_skill_path("sdlc-spec"))
    assert "sdlc spec new <slug> --key <KEY>" in text, "the verb writes the skeleton"
    assert "`**Status:** draft`" in text, "new specs are drafts"
    assert "sdlc spec approve <slug>" in text, "the verb writes the approval"
    assert "sdlc key claim" not in text, "the verb claims the key"
    approval = text[text.index("**Approve the spec:**") :]
    assert "affirmative" in approval.split("\n")[0], "approval waits for the user"
    assert "expect only" not in text and "pre-code trace errors" not in text


def case_annotation_documents_ranges_and_an_optional_spec_line():
    """ANNOTATION.md shows the `..` range and says the `SPEC:` line is optional."""
    text = read_text(os.path.join(ASSETS_DIRECTORY, "ANNOTATION.md"))
    assert re.search(r"[A-Z]+:REQ-\d+\.\.\d+", text), "no range example"
    header = text[text.index("## Header mechanics") :].split("```")[0]
    assert "`SPEC:" in header and "optional" in header, header


def case_adopt_skill_tags_code_with_the_verb():
    """`sdlc-adopt` tags code with `sdlc tag`; header-mechanics covers where it refuses."""
    text = read_text(get_skill_path("sdlc-adopt"))
    step = [line for line in text.splitlines() if line.startswith("7. **Tag code")]
    assert len(step) == 1, "one step tags code"
    assert "sdlc tag <file> <KEY:ID>" in step[0], "the step names the verb"
    assert "sdlc rules header-mechanics" in text, "and says where it refuses"
    assert "Emit `SPEC:`" not in text, "no instruction to write the header lines"


def case_adopt_skill_imports_foreign_specs_and_picks_subsystems_with_the_verbs():
    """`sdlc-adopt` imports with `sdlc adopt import`, picks with `survey`."""
    text = read_text(get_skill_path("sdlc-adopt"))
    assert "sdlc adopt survey" in text, "it picks the subsystem with the survey"
    assert "sdlc adopt import" in text, "and imports foreign specs with the verb"
    assert "--dry-run" in text, "the change plan carries the dry-run counts"
    assert "sdlc spec approve" in text, "the user approves each draft"
    assert "Never write" in text, "no spec is written by hand for an import"


def case_implement_skill_tags_code_with_the_verb():
    """`sdlc-implement` writes `IMPLEMENTS:`/`COVERS:` with `sdlc tag`, never by hand."""
    text = read_text(get_skill_path("sdlc-implement"))
    assert "sdlc tag <file> <KEY:ID>" in text, "the direct path names the verb"
    assert "never by hand" in text, "and forbids a hand-written header"


def case_spec_skill_writes_its_delta_with_the_verb():
    """`sdlc-spec` runs `sdlc spec delta` for a change to an existing spec."""
    text = read_text(get_skill_path("sdlc-spec"))
    assert "sdlc spec delta <slug>" in text, "the verb writes the delta"
    assert "date -u" not in text, "the verb stamps it"
    assert "sdlc promote" in text, "the delta is promoted into the spec"


def case_spec_skill_starts_from_the_feature_status():
    """`sdlc-spec` asks the CLI whether this is a new spec or a delta."""
    text = read_text(get_skill_path("sdlc-spec"))
    first = get_section(text, "## Steps").split("\n1. ")[0]
    assert "sdlc status --json --feature" in first, first
    assert "applies" in first and "delta" in first, "it reads the `applies` field"


def case_map_skill_has_a_maintain_mode():
    """`sdlc-map` keeps a map in good repair: the work `/sdlc-tend` used to do."""
    text = read_text(get_skill_path("sdlc-map"))
    assert "**Maintain mode**" in text, "no maintain mode"
    mode = text[text.index("**Maintain mode**") :].split("\n## ")[0]
    for marker in ("sdlc weed list", "sdlc map check", "sdlc ratchet update"):
        assert marker in mode, "maintain mode missing: %s" % marker
    assert "maintain" in text.split("---")[1].lower(), "the description names it"


def case_no_shipped_text_names_a_retired_skill():
    """`sdlc-quickfix` and `sdlc-tend` are retired: no skill, asset or doc names them."""
    for name in RETIRED_SKILL_NAMES:
        assert not os.path.exists(os.path.join(SKILLS_DIRECTORY, name)), name
    offenders = []
    for root_directory in (SKILLS_DIRECTORY, ASSETS_DIRECTORY):
        for directory, _, file_names in os.walk(root_directory):
            for file_name in file_names:
                path = os.path.join(directory, file_name)
                if not file_name.endswith((".md", ".py", ".json")):
                    continue
                text = read_text(path)
                for name in RETIRED_SKILL_NAMES:
                    if name in text:
                        offenders.append("%s names %s" % (path, name))
    for path in ("README.md", "AGENTS.md", ".sdlc/docs/architecture.md"):
        # The ADR that records the merge is the one place the old names belong.
        text = "\n".join(
            line
            for line in read_text(os.path.join(REPOSITORY_ROOT, path)).splitlines()
            if "ADR-015" not in line
        )
        for name in RETIRED_SKILL_NAMES:
            if name in text:
                offenders.append("%s names %s" % (path, name))
    assert not offenders, "; ".join(offenders)


def case_implement_skill_stops_on_a_draft_spec():
    """`sdlc-implement` stops on a draft spec and points to `/sdlc-spec`."""
    text = read_text(get_skill_path("sdlc-implement"))
    step_zero = [line for line in text.splitlines() if line.startswith("0. Run")][0]
    assert "`draft`" in step_zero, step_zero
    assert "stop and recommend `/sdlc-spec <slug>`" in step_zero


def case_router_skill_reads_status_and_names_one_step():
    """`sdlc` reads `sdlc status` and ends with its `--next` action block."""
    text = read_text(get_skill_path("sdlc"))
    assert "sdlc status --json" in text, "the state comes from the CLI"
    assert "sdlc status --next" in text, "the handoff is the CLI's action block"
    assert "tests not run" in text, "a green status is not a test result"
    assert "sdlc rules" in text, "the router prints one section, not the whole file"


def case_router_skill_writes_nothing_and_starts_no_skill():
    """`sdlc` is read-only and never chains into another skill (ADR-001)."""
    text = read_text(get_skill_path("sdlc"))
    assert "never create, edit, move or delete a file" in text
    assert "never start another skill" in text
    for command in (
        "sdlc init",
        "sdlc key claim",
        "sdlc spec",
        "sdlc promote",
        "git mv",
    ):
        assert command not in text, "read-only skill runs `%s`" % command


def case_only_the_router_skill_is_model_invocable():
    """The read-only router may be invoked by the model; every writing skill may not."""
    invocable = []
    for skill_name, path in get_skill_paths():
        if "disable-model-invocation: true" not in read_text(path):
            invocable.append(skill_name)
    assert invocable == ["sdlc"], invocable


def case_handoff_starts_from_the_status_next_step():
    """§ Session handoff tells every skill to carry the CLI's one next step."""
    conventions = read_text(os.path.join(ASSETS_DIRECTORY, "CONVENTIONS.md"))
    section = conventions.split("## Session handoff", 1)[1].split("\n## ", 1)[0]
    assert "sdlc status --next" in section, section


def get_skill_paths():
    """Yield (skill_name, SKILL.md path) for every sdlc-* skill."""
    for skill_name in sorted(os.listdir(SKILLS_DIRECTORY)):
        path = os.path.join(SKILLS_DIRECTORY, skill_name, "SKILL.md")
        if os.path.exists(path):
            yield skill_name, path


def get_template_paths():
    """Yield (name, path) for every shipped template."""
    for skill_name in sorted(os.listdir(SKILLS_DIRECTORY)):
        directory = os.path.join(SKILLS_DIRECTORY, skill_name, "assets", "templates")
        if not os.path.isdir(directory):
            continue
        for file_name in sorted(os.listdir(directory)):
            if file_name.endswith(".md"):
                yield "%s/%s" % (skill_name, file_name), os.path.join(
                    directory, file_name
                )


def get_section(text, heading):
    """Return the body of one `## ` section, or an empty string."""
    marker = "\n%s\n" % heading
    if marker not in text:
        return ""
    return text.split(marker, 1)[1].split("\n## ", 1)[0]


def get_skill_path(skill_name):
    """Return one skill's SKILL.md path."""
    return os.path.join(SKILLS_DIRECTORY, skill_name, "SKILL.md")


def get_unfenced_lines(text):
    """Yield (line_number, line) outside fenced code blocks."""
    is_inside_fence = False
    for line_number, line in enumerate(text.splitlines(), 1):
        if CODE_FENCE_PATTERN.match(line):
            is_inside_fence = not is_inside_fence
            continue
        if not is_inside_fence:
            yield line_number, line


def read_text(path):
    """Return a file's UTF-8 text."""
    with open(path, encoding="utf-8") as handle:
        return handle.read()


if __name__ == "__main__":
    sys.exit(run_cases(globals()))
