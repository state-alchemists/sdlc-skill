---
name: sdlc-adopt
description: "Use when an existing project keeps its specs, ADRs or docs outside `.sdlc/`, or its code carries no trace headers. Relocates legacy artifacts preserving git history, reverse-engineers specs from code, annotates source and tests, and completes setup (steering docs and `.sdlc/rules.md`). Presents one change plan before writing anything."
disable-model-invocation: true
user-invocable: true
---
# Skill: sdlc-adopt

Read `.sdlc/CONVENTIONS.md` (§ Legacy layout, § Session handoff) and `.sdlc/ANNOTATION.md`. Missing `.sdlc/templates/`? Stop after Phase 1 and tell the user to run `/sdlc-init` first.

**Hard rule:** write nothing until the user approves the Phase 2 Change Plan. Never edit application logic, dependencies, or test behaviour.

## Phase 1: Survey & Classify (read-only)

1. Apply `.sdlc/CONVENTIONS.md` § Legacy layout (by content, never by directory name). Never move a project's own non-SDLC `docs/` or `ARCHITECTURE.md`.
2. Classify needed modes (fixed order **A → B → C**):
   - **Mode A (Layout):** confirmed legacy artifacts, separate `test-plan.md`, or unkeyed tags.
   - **Mode A tail:** missing steering docs, `AGENTS.md`, or `.sdlc/rules.md` *after* Mode A relocates legacy files. (If nothing needs relocating and only docs/rules are missing, stop and route to `/sdlc-init` brownfield instead.)
   - **Mode B (Specs):** source files with no `spec.md` covering them.
   - **Mode C (Annotation):** specs exist, but code lacks `SPEC:`/`IMPLEMENTS:`/`COVERS:`/`@sdlc` headers.
3. Record baseline counts: source files in scope, tagged source/test files, specs, cited ADRs.

## Phase 2: Change Plan (Approval Gate)

Present one table of planned changes with **Risk** and **Effect**, plus an explicit risk register (non-doc path references in CI/manifests, path-checking linters, Mode C file count, skipped generated/vendored files, dirty `git status`, git reversibility) and **What will NOT change** (no logic edits, no renamed symbols). Accept full or partial approval (`Mode A only`, `Modes A+B only`, or stop).

## Phase 3: Migrate (Modes A–C)

Run the modes the survey found necessary, in the fixed order A → B → C, and only the ones the user approved.

## Mode A — Layout Migration

1. Run `sdlc adopt import legacy` (after `--dry-run` in the plan): it `git mv`s each legacy artifact into `.sdlc/` and refuses, moving nothing, if a target exists.
2. Fold standalone `test-plan.md` into `spec.md` under `## Test Plan` (unless `CONVENTIONS.md` keeps them separate), keeping every `UT-*`/`IT-*` ID verbatim, then `git rm` the old file.
3. Repoint every reference (including CI/build files) and re-grep to confirm zero remain.
4. Re-key unkeyed tags (`@sdlc REQ-NNN` → `@sdlc <KEY>:REQ-NNN`, same for `IMPLEMENTS:`/`COVERS:`).
5. Run `sdlc check` before proceeding.

### Mode A tail — Complete Setup

If `.sdlc/rules.md`, `{docs_root}/{product,tech,test-strategy}.md`, or root `AGENTS.md` is missing after relocation, ask separately (do not reuse Phase 2 approval). On approval, run `/sdlc-init`'s **Phase 3b–Phase 5** directly on the relocated tree to fill only missing files — do not restate init's steps here.

## Mode B — Specs

**Specs in another tool's layout** (Kiro, Spec Kit, OpenSpec — `sdlc status` lists them as foreign): put `sdlc adopt import <kiro|speckit|openspec> --dry-run` in the Change Plan with its requirement and Note counts. On approval run `sdlc adopt import <kind>`; it writes one draft per source and leaves the source alone. Then walk the user through each draft: fix every requirement its `## Imported IDs` table marks with a Note, then the user approves with `sdlc spec approve <slug>`. Never write or reword an imported spec by hand beyond those fixes.

**Specs from code:** run `sdlc adopt survey` and take only the subsystem it names next (reject "whole project"). Read every source and test file in scope, extract behaviour into uppercase canonical EARS (recording `file:line`, omitting `AC-*` citations when no problem brief exists), infer the Correctness properties listed in `.sdlc/templates/spec.md`, and derive `## Test Plan` from existing tests. Present new specs as Tier-2 (existing specs: drift report + Tier-1 diff). Never invent compliance.

## Mode C — Annotate the Code

Comments and headers only per `.sdlc/ANNOTATION.md` (never logic, formatting, or imports; skip generated/vendored files and list every skip). Write each file's `IMPLEMENTS:`/`COVERS:` header with `sdlc tag <file> <KEY:ID>...`, never by hand (it picks the comment syntax and placement, merges into an existing header, and refuses an ID no spec defines); add `@sdlc` tags, and a one-line `@sdlc-adr` only where a reader could re-break an ADR, per `.sdlc/ANNOTATION.md`. Run the project test suite immediately; if any test fails, revert the broken file (`git checkout -- <file>`) and report.

## Phase 4: Verify & Handoff

Run `sdlc check` (plus `sdlc ratchet update` if brownfield shape baselines are needed) and the project's test suite. Report a before/after adoption table and name anything still unadopted. End with a Session handoff action block (CONVENTIONS.md § Session handoff; never list `/sdlc-init` after Mode A ran), then stop.
