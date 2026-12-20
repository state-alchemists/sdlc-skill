---
name: sdlc-spec
description: "Use when a feature needs a spec, or an existing spec needs a change. `sdlc status --feature` says which: a new feature gets `.sdlc/specs/<slug>/spec.md` in canonical uppercase EARS with a Code Layout and a Test Plan; a change to an existing spec gets a delta, the minimal code change, and `sdlc promote` into the spec."
disable-model-invocation: true
user-invocable: true
---
# Skill: sdlc-spec

## When to use

Use when a feature needs a spec, or an existing spec needs a change of 1–3 requirements with no new architecture. A bigger change is a new spec under a new feature name. Not to build the code (`/sdlc-implement`) or to approve code (`/sdlc-review`).

## Steps

0. Run `sdlc status --json --feature <name>`. Its `applies` field says which path: `spec` (no spec yet) or `delta` (one exists); it also gives the Feature Key and `next_req`. CLI missing → ask the user to install it and stop.

**A new spec (`applies: spec`)**

1. Read the problem brief, the entity dictionary and `{docs_root}/{product,tech,architecture,test-strategy}.md` when they exist; never edit the brief or dictionary silently. Slugify the feature name (3–10 requirements is the sweet spot) and propose a unique `<KEY>`; do not claim it yet.
2. Write the requirements as a flat numbered list in uppercase EARS (`sdlc rules feature-slugs-ears--ids`), each citing an existing `AC-*` (omit citations only when no brief exists). On a re-run keep IDs and retire dropped ones in place.
3. Write the design (only the properties that apply, no `N/A` rows), a `## Code Layout` table (one responsibility per row, no `utils`/`misc`/`common`) and a `## Test Plan` mapping every `REQ-*` and `NFR-*` to `UT-*`/`IT-*`/`E2E-*` rows in the naming of `test-strategy.md`.
4. Ask once for the draft (the diff when overwriting). On a yes run `sdlc spec new <slug> --key <KEY> --name "<Title>"`: it claims the key and writes the skeleton with `**Status:** draft`. Fill the body, run `sdlc check --feature <slug>` and report what it said.
5. **Approve the spec:** ask whether it is approved; only on the user's affirmative run `sdlc spec approve <slug>`. It refuses while a `{{` placeholder or a non-trace error is left. `/sdlc-spec <slug>` on an existing draft starts here.

**A change to an existing spec (`applies: delta`)**

1. Ask what changes and what does not, in one or two sentences.
2. Run `sdlc spec delta <slug>`: it writes `.sdlc/specs/<slug>/quickfix-<TIMESTAMP>.md` and prints the next free `REQ-*`. Fill it in EARS under ADDED / MODIFIED / REMOVED; never edit `spec.md` directly.
3. Make the smallest code change the delta says, with headers from `sdlc tag` (remove the tags of REMOVED IDs) and no unrelated refactoring.
4. Run the tests and linter in `.sdlc/config.json` → `commands`, then `sdlc check --feature <slug> --strict` (and `sdlc map check` if `.sdlc/map/map.json` exists). Retry at most twice.
5. Ask whether to promote; on a yes run `sdlc promote .sdlc/specs/<slug>/quickfix-<TIMESTAMP>.md --yes`, otherwise keep the delta standalone.

## Rules

`sdlc rules feature-slugs-ears--ids` (EARS, IDs, status), `sdlc rules code-shape` (layout and names), `sdlc rules review-independence` (who may approve), `sdlc rules dates--approval-tiers` (what needs a yes), `sdlc rules header-mechanics` (where a header goes).

## Handoff

Run `sdlc status --next` and paste its output: `/sdlc-implement <slug>` once a new spec is approved, `/sdlc-spec <slug>` while it is a draft, or a PR or `/sdlc-review <slug>` in a fresh session after a delta. Then stop.
