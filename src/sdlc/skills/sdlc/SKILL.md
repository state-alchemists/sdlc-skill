---
name: sdlc
description: "Use when someone asks where a project stands, what to do next, or how to start with spec-driven development: an empty repo, existing code with no specs, specs from Kiro, Spec Kit or OpenSpec, a half-built feature, or changes ready for review. Reads the project's state with `sdlc status` and names the one next step. Writes nothing."
user-invocable: true
---
# Skill: sdlc

The way in for every project. Read-only: never create, edit, move or delete a file, and never start another skill. This one ends by naming the next step for the user to run (ADR-001).

## Workflow

1. **CLI first:** `sdlc --version`. Missing? Tell the user to install it (`pipx install zrb-sdlc-skill`), then stop.
2. **Read the state:** run `sdlc status --json`. If the user named a feature, add `--feature <slug>`.
3. **Explain in at most three lines:**
   - the state, from `state`;
   - the facts that decided it, from `facts` (for example "9 source files, 0 traced", or the kind and path of each entry in `facts.foreign`);
   - the reason, `next.why`.

   When `facts.tests_run` is false, say "tests not run": status never runs the suite, so `green` is not a test result.
4. **Fit the ask:** if the user asked for something specific, name the lane that matches it:
   - no requirement changes → edit, then `sdlc check --diff --strict`;
   - 1–3 requirement changes on an existing spec, or a new capability → `/sdlc-spec <slug>` (`sdlc status --feature <slug>` says which);
   - keeping the code map in repair → `/sdlc-map` in maintain mode;
   - changes ready for a verdict → `/sdlc-review`.

   If that lane and `next` disagree, say why in one line and list both, `next` first. For example, a project with no `.sdlc/` needs `/sdlc-init` before any spec can be written.
5. **Only the rules this step needs:** for each anchor in `read`, run `sdlc rules <anchor>`; it prints that one section, from the project's copy when there is one. Mention only what changes the next step.
6. **Nothing due:** when `next` is null, say the checks are clean and nothing is due, and stop there.

## Handoff

End with the Session handoff action block (`.sdlc/CONVENTIONS.md` § Session handoff): run `sdlc status --next` and paste its output as it is. If step 4 chose a different lane, add that lane as a second line. Then stop.
