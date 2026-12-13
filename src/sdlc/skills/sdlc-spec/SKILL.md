---
name: sdlc-spec
description: "Use when an approved feature needs its spec written before any code exists. Generates one `.sdlc/specs/<slug>/spec.md` with canonical uppercase EARS requirements, Code Layout, design properties, and Test Plan."
disable-model-invocation: true
user-invocable: true
---
# Skill: sdlc-spec

Read `.sdlc/CONVENTIONS.md`, `.sdlc/rules.md`, `{docs_root}/{product,tech,architecture,test-strategy}.md`, `{docs_root}/adr/*.md`, and `.sdlc/requirements/{problem-brief,entity-dictionary}.md`. Fill `.sdlc/templates/spec.md`. Never edit single-writer brief/dictionary silently (entity edits require Tier-1 opt-in).

## Workflow

1. **Slug & Feature Key:** slugify the feature name (sweet spot: 3–10 `REQ-*`; smaller → `/sdlc-quickfix`) and propose the unique `<KEY>` in the approval batch at step 5 — do not claim it yet.
2. **EARS requirements:** flat numbered list using uppercase canonical EARS keywords (one SHALL per requirement, no vague terms), each citing an existing `AC-*` from `problem-brief.md` (omit citations only when no brief exists). On re-run, keep existing IDs and retire dropped ones in place (`REMOVED (YYYY-MM-DD) — reason`).
3. **Design & Code Layout:** include only applicable Correctness properties (no `N/A` rows), brief `NFR-*` citations, explicit exemption headings only per CONVENTIONS.md, and a `## Code Layout` table proposing the feature directory hierarchy (one responsibility per row, respecting `shape.max_files_per_directory`, no `utils`/`misc`/`common` dumps).
4. **Test Plan:** map every `REQ-*` and non-exempt `NFR-*` to `UT-*`/`IT-*`/`E2E-*` rows using `test-strategy.md`'s naming convention (include `PBT-*` only when a property-testing tool is configured).
5. **Approve, claim, write, check:** present the draft as Tier-2 (Tier-1 diff if overwriting). On approval, claim the unique key atomically via `sdlc key claim <KEY> <slug>`, write the spec, then run `sdlc check --feature <slug>` — expect only `trace-code`/`trace-test` errors, since no code exists yet — and report what it said.

## Handoff

End with a Session handoff action block (CONVENTIONS.md § Session handoff) naming `sdlc implement <slug>` / `/sdlc-implement <slug>` and noting expected pre-code trace errors, then stop.
