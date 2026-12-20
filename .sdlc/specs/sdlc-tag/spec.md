# Feature Spec: sdlc tag

**Feature Key:** TAG
**Status:** approved 2026-12-20

## Why

A traceability header is the one thing the gate reads in every source and test file, and the one thing a model gets wrong by hand: it lands above a shebang or inside a docstring, wraps past the line limit, drops an ID when it merges, or invents a second header beside the first. The rules are in `ANNOTATION.md`, which a model has to read, and apply, every time. Placing and merging a header is deterministic, so it becomes one command that is right by construction, and the gate's own fix text can name it.

## Requirements

- `REQ-001` (AC-004): WHEN `sdlc tag <file> <ID>...` runs, the CLI SHALL write one `COVERS:` line holding the IDs when the file is a test and one `IMPLEMENTS:` line otherwise, or the line named by `--role`, in the comment syntax the file extension has under `.sdlc/config.json` `comments` and the defaults.
- `REQ-002` (AC-004): WHEN the CLI places a new header, the CLI SHALL put it after the shebang, the encoding line, the licence block and the Python module docstring, and, in a `.vue`, `.svelte` or `.astro` file, after the line where its `<script>` tag closes, with one blank line after it.
- `REQ-003` (AC-004): WHEN the file already carries a header of the same kind, the CLI SHALL keep every ID in it, add the new IDs, and write them sorted, with each run of three or more consecutive IDs as one range.
- `REQ-004` (AC-004): WHEN the IDs do not fit the line limit, the CLI SHALL continue them on the next comment line, splitting only after a comma.
- `REQ-005` (AC-004): WHEN every requested ID is already in the file's header of that kind, the CLI SHALL leave the file byte-identical, whatever the layout or width of that header.
- `REQ-006` (AC-004): IF an ID, or an ID in a range, is defined by no spec, or an unkeyed ID is defined by more than one, THEN the CLI SHALL exit 2 and write nothing, naming each ID.
- `REQ-007` (AC-004): IF the file cannot carry a header, or its comment syntax is not declared, or the file holds a header line the CLI cannot read as IDs, or a component file has no script or holds code on the line its `<script>` tag closes, THEN the CLI SHALL exit 2 and write nothing, naming the reason and, for a component file, what to do next.
- `REQ-008` (AC-016): WHEN `--dry-run` is given, the CLI SHALL print the line it would write and the line it would write it at, leaving the file unchanged.
- `REQ-009` (AC-016): WHEN `--json` is given, the CLI SHALL print one JSON object with `ok`, `message`, `path`, `kind`, `ids`, `line` and `changed`.
- `REQ-010` (AC-004): The `implement` prompt SHALL tell the coding agent to write headers with `sdlc tag` and not to write a `SPEC:` line.

## Design & Contracts

### CLI

`sdlc tag <file> <ID-or-range>... [--role implements|covers] [--dry-run] [--json] [--root DIR]`

| Outcome | Exit |
|---------|------|
| Header written, merged or already complete | `0` |
| Any refusal below | `2` |

- **IDs:** `KEY:REQ-001`, `KEY:REQ-001..005`, or an unkeyed `REQ-001` when exactly one spec defines it (the CLI writes the key). Every expanded ID must be defined by a spec, draft or approved. An invalid range is a refusal that names it.
- **Role:** a file the validator classifies as a test gets `COVERS`, anything else `IMPLEMENTS`. A documentation file is refused: the validator never scans it.
- **Comment syntax:** the extension tables and `comments` overrides the validator already reads. A line leader wins over a block pair, except `.css`, `.scss`, `.less` and `.styl`, which take `/* */`; `.vue`, `.svelte` and `.astro` take `//` inside the first `<script>` block. An extension in neither table, or one `ANNOTATION.md` calls ambiguous (`.m`, `.h`, `.pl`, `.t`, `.sc`, `.res`) with no `comments` entry, is refused, as the reference says to ask.
- **Placement** follows `ANNOTATION.md` § Placement anchors: after the shebang, the encoding or magic comment, the licence or copyright block, the Python module docstring (found with `ast`), `<?php`, the XML prolog and doctype, the line where the first `<script>` tag closes (a component whose script shares that line with code, or has none, is refused with a next step), a leading SQL tool directive (`-- +goose`, `-- migrate:`) or Haskell pragma. A file that already has a `SPEC:`, `IMPLEMENTS:` or `COVERS:` line takes the new line beside it. Other languages that need a docstring anchor (`.ex`, `.clj` and relatives) are refused, naming the docstring: place the header by hand.
- **Refused formats:** `.json`, `.geojson`, `.csv`, `.tsv`, `.lock`, `.ipynb` and the binary extensions the validator skips; `ANNOTATION.md` § Formats that cannot carry a comment says to tag the code that loads them.
- **Line limit:** `opinions.lines.max_line_length` when set, else 88. A continuation line is read by the validator as part of the tag (VAL:REQ-029). A single ID longer than the limit stays whole.
- **Ranges** are written for runs of three or more IDs with one key, prefix, letter and digit width; two consecutive IDs stay listed. The order is `REQ`, `NFR`, `UT`, `IT`, `E2E`, `PBT`, as the shipped headers already have it.
- **Safety net:** the CLI re-reads the new text with the validator's own tag parser and writes only when every requested ID, and every ID that was already there, is read back. A header the validator would not count is never written.
- **Not written:** a `SPEC:` line. The key in each ID names the spec (VAL:REQ-034), and an existing `SPEC:` line stays as it is.

## Code Layout

| Path | Owns | Depends on |
|------|------|------------|
| `src/sdlc/artifacts/tag_header.py` | Finding, merging, wrapping and placing a header in text: pure functions over text and comment lines | stdlib, `id_ranges.py`, `placement/` |
| `src/sdlc/artifacts/placement/` | Finding the `<script>` tag's closing line in a component file and the `<?php` line, or saying why there is none | stdlib |
| `src/sdlc/workflow/tag_file.py` | Reading the file, role, syntax, line limit and valid IDs; the safety net; the write | `tag_header.py`, `id_ranges.py`, `config/`, `checks/`, `traceability/` |
| `src/sdlc/cli/commands/artifacts.py` | The `sdlc tag` parser and handler | `tag_file.py` |
| `src/sdlc/workflow/implement.py` | The `sdlc tag` instruction in the implement prompt | stdlib |

## Test Plan

*Test naming convention: `case_<behaviour_stated_as_a_sentence>` in `tests/test_sdlc_tag.py`.*

| ID | Req | Test Name | Scenario / Assertion |
|----|-----|-----------|----------------------|
| UT-001 | REQ-001 | `case_a_test_file_gets_covers_and_a_source_file_implements`, `case_a_relative_path_is_read_against_root` | the same IDs on `tests/test_a.py` and `src/a.py`; `--role` overrides; `.ts`, `.css`, `.html`, `.sql` get their own comment syntax |
| UT-002 | REQ-002 | `case_the_header_goes_after_the_preamble` | shebang, encoding line, licence block, Python docstring, `<?php`, XML prolog, SQL directive → the header follows each, with a blank line after |
| UT-012 | REQ-002 | `case_a_component_file_is_tagged_inside_its_script` | `.vue` and `.svelte` → `//` after the line where `<script` closes (a tag over several lines, a `>` in a quoted attribute); `.astro` → after its opening `---`, or after `<script` without one; the validator reads each header, and an HTML comment still counts |
| UT-013 | REQ-007 | `case_a_component_script_that_cannot_hold_a_header_is_refused` | code on the `<script>` line, no script (`.vue`, `.svelte`, `.astro`), a `.php` with no `<?php` → exit 2, nothing written, a next step, no `no a` |
| UT-003 | REQ-003 | `case_merging_keeps_every_id_sorted_with_ranges` | a copy of `src/sdlc/traceability/engine.py` with one ID added → the header line becomes sorted with ranges for runs, every other line and the `SPEC:` line untouched |
| UT-004 | REQ-004 | `case_a_long_header_wraps_after_a_comma` | a copy of a wrapped test header plus many IDs, width 88 → continuation lines, no ID split, every line within the limit; the validator reads every ID |
| UT-005 | REQ-005 | `case_running_twice_changes_nothing` | each fixture above, run twice → identical bytes the second time; CRLF kept |
| UT-011 | REQ-005 | `case_an_id_already_in_the_header_leaves_the_file_alone` | a header wider than 88 columns, or the same kind written twice, and an ID already in it → identical bytes, `changed` false; a new ID still merges |
| UT-006 | REQ-006 | `case_an_undefined_or_ambiguous_id_is_refused` | an ID no spec defines, a range past the spec end, an invalid range, an unkeyed ID in two specs → exit 2, nothing written, each named |
| UT-007 | REQ-007 | `case_a_file_that_cannot_carry_a_header_is_refused` | `.json`, `.md`, an unknown extension, `.h` with no declaration, a header line holding prose → exit 2, nothing written |
| UT-008 | REQ-008 | `case_dry_run_prints_and_writes_nothing` | the output names the line and its position; the file is unchanged |
| UT-009 | REQ-009 | `case_json_output_carries_the_header_facts` | the keys of REQ-009, `changed` false on the second run |
| UT-010 | REQ-010 | `case_the_implement_prompt_names_sdlc_tag` | the prompt contains `sdlc tag` and no `SPEC:` |

## Rules compliance

- RULE-001: stdlib only (`ast`, `re`, `pathlib`).
- RULE-003: every row above is to be seen failing against the parent source.
- RULE-004: the placement rules stay in `ANNOTATION.md`; the command implements them and cites the anchors by name.
- RULE-006 (no model in the gate): untouched; the command is deterministic.
