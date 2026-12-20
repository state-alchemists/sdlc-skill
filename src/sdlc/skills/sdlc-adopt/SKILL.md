---
name: sdlc-adopt
description: "Use when an existing project keeps its specs, ADRs or docs outside `.sdlc/`, or its code carries no trace headers. Relocates legacy artifacts preserving git history, reverse-engineers specs from code, annotates source and tests, and completes setup (steering docs and `.sdlc/rules.md`). Presents one change plan before writing anything."
disable-model-invocation: true
user-invocable: true
---
# Skill: sdlc-adopt

## When to use

Use when a project keeps specs, ADRs or docs outside `.sdlc/` (legacy layout, or Kiro, Spec Kit or OpenSpec specs), or its code carries no trace headers. Not for an empty repo (`/sdlc-init`) or a spec for a new feature (`/sdlc-spec`). Never edit application logic, dependencies or test behaviour.

## Steps

0. Run `sdlc status --json`. Missing `.sdlc/templates/` → stop and send the user to `/sdlc-init`. Nothing foreign, untraced, unspecced or untagged (an approved spec whose code carries no headers) → stop and say why.
1. Survey, read-only: `sdlc rules legacy-layout` says how to recognise legacy artifacts (by content, never by directory name; never move a project's own non-SDLC `docs/` or `ARCHITECTURE.md`). Note which of these apply, in this order:
   - **relocate:** confirmed legacy artifacts, a separate `test-plan.md`, or unkeyed tags;
   - **finish setup:** steering docs, `AGENTS.md` or `.sdlc/rules.md` still missing after relocating (with nothing to relocate, send the user to `/sdlc-init` instead);
   - **document from code:** source files no `spec.md` covers, or specs in Kiro, Spec Kit or OpenSpec form;
   - **tag code:** specs exist but the code carries no headers.
   Record counts: source files, tagged files, specs, cited ADRs.
2. **Change plan:** show one table of planned changes with risk and effect, a risk list (paths named in CI or manifests, path-checking linters, how many files get tagged, skipped generated or vendored files, a dirty `git status`, whether git can undo it) and **what will NOT change** (no logic edits, no renamed symbols). Put `sdlc adopt import <kind> --dry-run` counts in it. Write nothing until the user approves; accept full or partial approval.
3. **Relocate:** run `sdlc adopt import legacy` (after `--dry-run`): it moves each artifact into `.sdlc/` with `git mv` and refuses, moving nothing, if a target exists. Fold a standalone `test-plan.md` into `spec.md` under `## Test Plan` keeping every `UT-*`/`IT-*` ID, then `git rm` it. Repoint every reference (CI and build files too) and re-grep until none is left. Re-key unkeyed tags (`@sdlc REQ-NNN` → `@sdlc <KEY>:REQ-NNN`). Run `sdlc check`.
4. **Finish setup** (ask again; the plan's yes does not cover it): follow `/sdlc-init` steps 3–4 on the relocated tree, for only the missing files.
5. **Document from code, other tools' specs:** `sdlc adopt import <kiro|speckit|openspec>` writes one draft per source and leaves the source alone. Walk the user through each draft: fix every requirement its `## Imported IDs` table marks with a Note, then the user approves with `sdlc spec approve <slug>`. Never write or reword an imported spec by hand beyond those fixes.
6. **Document from code, plain code:** run `sdlc adopt survey` and take only the subsystem it names next (never "whole project"). Read every source and test file in scope, extract behaviour into uppercase EARS (recording `file:line`; no `AC-*` citations without a problem brief), derive the correctness properties of `.sdlc/templates/spec.md` and the `## Test Plan` from existing tests. Show new specs and ask once; for an existing spec show a drift report and ask per item. Never invent compliance.
7. **Tag code:** comments and headers only, never logic, formatting or imports; skip generated and vendored files and list each skip. Write each file's `IMPLEMENTS:`/`COVERS:` header with `sdlc tag <file> <KEY:ID>...`, never by hand; add `@sdlc` tags, and a one-line `@sdlc-adr` only where a reader could re-break an ADR. Run the project's tests at once; if one fails, `git checkout -- <file>` the broken file and report.
8. Run `sdlc check` (and `sdlc ratchet update` when an existing project needs baselines) and the project's tests. Report a before-and-after table and name what is still unadopted.

## Rules

`sdlc rules legacy-layout`, `sdlc rules placement-anchors` and `sdlc rules header-mechanics` (where a header goes), `sdlc rules feature-slugs-ears--ids`.

## Handoff

Run `sdlc status --next` and paste its output (never `/sdlc-init` after relocating). Then stop.
