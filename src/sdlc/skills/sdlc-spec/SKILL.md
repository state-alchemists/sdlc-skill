---
name: sdlc-spec
description: "Use when a feature needs a spec, or an existing spec needs a change. `sdlc status --feature` says which: a new feature gets `.sdlc/specs/<slug>/spec.md` in canonical uppercase EARS with a Code Layout and a Test Plan; a change to an existing spec gets a delta, the minimal code change, and `sdlc promote` into the spec."
disable-model-invocation: true
user-invocable: true
---
# Skill: sdlc-spec

Read `.sdlc/CONVENTIONS.md` (§ Review independence, § Code shape), `.sdlc/ANNOTATION.md`, `.sdlc/rules.md`, `.sdlc/config.json`, and `.sdlc/requirements/{problem-brief,entity-dictionary}.md`; for a new spec also `{docs_root}/{product,tech,architecture,test-strategy}.md` and `{docs_root}/adr/*.md`. Never edit the single-writer brief or dictionary silently (entity edits need the user's opt-in).

## Workflow

1. **New spec or delta?** Run `sdlc status --json --feature <name>`. Its `applies` field says which: `spec` means no spec exists yet (go to *A new spec*); `delta` means one does (go to *A change to an existing spec*). It also gives the Feature Key and the `next_req`. `sdlc --version` failing means the CLI is missing: stop and ask the user to install it.

## A new spec (`applies: spec`)

2. **Slug and Feature Key:** slugify the feature name (sweet spot 3–10 `REQ-*`) and propose the unique `<KEY>` in the approval batch at step 6; do not claim it yet.
3. **EARS requirements:** a flat numbered list in uppercase canonical EARS (one SHALL per requirement, no vague terms), each citing an existing `AC-*` from `problem-brief.md` (omit citations only when no brief exists). On re-run keep existing IDs and retire dropped ones in place (`REMOVED (YYYY-MM-DD) — reason`).
4. **Design and Code Layout:** only the Correctness properties that apply (no `N/A` rows), brief `NFR-*` citations, exemption headings only per CONVENTIONS.md, and a `## Code Layout` table (one responsibility per row, within `shape.max_files_per_directory`, no `utils`/`misc`/`common`).
5. **Test Plan:** map every `REQ-*` and non-exempt `NFR-*` to `UT-*`/`IT-*`/`E2E-*` rows in `test-strategy.md`'s naming convention (`PBT-*` only when a property-testing tool is configured).
6. **Approve, claim, write, check:** show the draft (the diff when overwriting). On approval run `sdlc spec new <slug> --key <KEY> --name "<Title>"`: it claims the key atomically and writes the skeleton with `**Status:** draft`. Fill the body, then run `sdlc check --feature <slug>` (a draft with no code is clean, with one `trace-pending` INFO) and report what it said.
7. **Approve the spec:** ask whether the spec is approved. Only on the user's affirmative run `sdlc spec approve <slug>`: it writes `**Status:** approved <today>` and refuses while a `{{` placeholder or a non-trace error is left. `/sdlc-spec <slug>` on an existing draft starts here.

## A change to an existing spec (`applies: delta`)

For 1–3 requirement changes with no new architecture; a bigger change is a new spec under a new feature name. Missing spec? Run `sdlc status`.

2. **Confirm scope:** say what changes and what does not, in 1–2 sentences.
3. **Write the delta:** run `sdlc spec delta <slug>`; it writes `.sdlc/specs/<slug>/quickfix-<TIMESTAMP>.md` from the template and prints the path and the next free `REQ-*`. Fill it with canonical EARS under `ADDED` / `MODIFIED` / `REMOVED`. Do not edit `spec.md` directly.
4. **Make the minimal change:** only what the delta says, in the code shape of CONVENTIONS.md and the headers `sdlc tag` writes (remove the tags of `REMOVED` IDs). No refactoring of unrelated code.
5. **Check, here and not independently:** run the tests and linter named in `.sdlc/config.json` → `commands`, then `sdlc check --feature <slug> --strict`, and `sdlc map check` if `.sdlc/map/map.json` exists. Retry cap 2.
6. **Promote:** on the user's affirmative run `sdlc promote .sdlc/specs/<slug>/quickfix-<TIMESTAMP>.md --yes` (it archives the delta and updates `spec.md` without renumbering IDs), or keep the delta standalone if declined.

## Handoff

End with a Session handoff action block (CONVENTIONS.md § Session handoff): `sdlc implement <slug>` / `/sdlc-implement <slug>` once a new spec is approved, `/sdlc-spec <slug>` while it is a draft, or a PR or `/sdlc-review <slug>` in a fresh session after a delta. Then stop.
