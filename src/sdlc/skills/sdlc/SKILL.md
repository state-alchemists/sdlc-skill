---
name: sdlc
description: "Use when someone asks where a project stands, what to do next, or how to start with spec-driven development: an empty repo, existing code with no specs, specs from Kiro, Spec Kit or OpenSpec, a half-built feature, or changes ready for review. Reads the project's state with `sdlc status` and names the one next step. Writes nothing."
user-invocable: true
---
# Skill: sdlc

## When to use

Use to learn where a project stands or what to do next. It only reads: never create, edit, move or delete a file, and never start another skill (ADR-001). Not for doing the work: the user runs the skill it names. To do the work, the user runs the skill it names.

## Steps

0. Run `sdlc --version`; if it fails, tell the user to install the CLI (`pipx install zrb-sdlc-skill`) and stop. Then run `sdlc status --json`, adding `--feature <slug>` when the user named a feature.
1. Say, in at most three lines: the state (`state`), the facts behind it (`facts`, for example "9 source files, 0 traced", or the kind and path of each `facts.foreign` entry) and the reason (`next.why`). When `facts.tests_run` is false, say "tests not run": status never runs the suite, so `green` is not a test result.
2. If the user asked for something specific, name the lane that fits it:
   - no requirement changes → edit, then `sdlc check --diff --strict`;
   - 1–3 requirement changes on an existing spec, or a new capability → `/sdlc-spec <slug>` (`sdlc status --feature <slug>` says which);
   - keeping the code map in repair → `/sdlc-map` in maintain mode;
   - changes ready for a verdict → `/sdlc-review`.

   If that lane and `next` disagree, say why in one line and list both, `next` first. A project with no `.sdlc/` needs `/sdlc-init` before any spec can be written.
3. When `next` is null, say the checks are clean and nothing is due, and stop.

## Rules

For each anchor in `read`, run `sdlc rules <anchor>`: it prints that one section, from the project's copy when there is one. Mention only what changes the next step.

## Handoff

Run `sdlc status --next` and paste its output as it is. If step 2 chose a different lane, add that lane as a second line. Then stop.
