# Evals

Per-skill golden examples plus a deterministic runner for measuring whether a skill change improves or regresses output quality. Without a measurement harness, a prompt tweak that improves one case while regressing three goes unnoticed — this directory catches that.

Anthropic's skill-authoring guidance recommends **≥3 evaluation scenarios per skill**, authored before extensive documentation, and a **no-skill baseline** to measure against. There is no built-in runner, so the plugin ships its own (`run.py`).

## Status

**Coverage: three cases per skill, the count the guidance recommends.**

**Runner: implemented, two layers.** `run.py` grades the deterministic `checks.json` assertions in every case — enough to run in CI with no LLM. `run.py --judge` sends a case's `rubric.json` criteria and the produced output to a chat endpoint and grades the semantic half (tone, completeness, "no hallucinated stakeholders"); a criterion the judge cannot point at fails. CI never reaches the judge, and no case depends on it to catch a regression.

## Layout

```
evals/
  README.md                 # this file
  run.py                    # rule-based runner
  judge.py                  # optional LLM judge behind --judge
  case_definition.py        # case structure, checks.json and rubric.json linting
  golden/                   # one subdirectory per skill, three cases each
    sdlc-init/
      personal-todo-app/            # greenfield interview into the four steering docs
      brownfield-node-service/      # tech.md from the manifest, only the gaps interviewed
      legacy-layout-confirmed/      # scaffolding only, hand off to /sdlc-adopt
    sdlc-adopt/
      legacy-layout-migration/      # relocation, folded test plan, re-keyed tags
      missing-templates/            # no .sdlc/templates/: stop after the survey
      annotation-revert/            # Mode C, a failing test reverts one file
    sdlc-plan/
      team-bookmarks/               # interview answers into brief, dictionary, ADRs
      expense-splitter-rerun/       # existing ids kept verbatim, an AC reword refused
      reservation-adr-conflict/     # a field-type conflict raised as Tier-1
    sdlc-spec/
      email-verification/           # canonical EARS, folded test plan, PBT, outside-code NFR
      no-problem-brief/             # no AC citations, still canonical EARS
      drop-on-rerun/                # a dropped REQ retired in place, ids stable
    sdlc-implement/
      go-layout-no-src/             # colocated Go tests, no src/ + tests/ assumption
      spec-without-test-plan/       # stop and recommend /sdlc-spec
      empty-commands-test/          # tests-missing: stop before claiming green
    sdlc-quickfix/
      login-error-message/          # small delta, promote by default
      scope-refusal-four-requirements/   # too big for a quickfix, route to /sdlc-spec
      promotion-declined-standalone-delta/  # the delta stands alone, ids not renumbered
    sdlc-review/
      login-error-message/          # a rule violation mapped to REQUEST CHANGES
      in-session-self-review/       # the author reviewing: verdict capped at COMMENT
      reviewer-edited-tree/         # Reviewer Isolation FAIL, REQUEST CHANGES
    sdlc-tend/
      stale-citation/               # a moved path fixed from the code, claim kept
      unenforced-invariant/         # a bog row becomes a checker that keeps its plant
      checker-never-failed/         # an unproven checker is not wired in
    sdlc-next/
      legacy-and-kiro/              # another tool's spec and the old layout: init first, nothing moved
      green-dirty-tree/             # tests not run is said; review the changes, no slug
      ask-before-scaffolding/       # the ask and the state disagree: both named, state first
    sdlc-map/
      billing-service/              # one story page for a CLI entry point
      unopened-hop/                 # an unreadable hop stays Unverified with a Settle command
      arrival-question-first/       # the arrival question is asked before any page
```

All graded paths use the canonical layout: artifacts under `.sdlc/` (steering docs `.sdlc/docs/`, requirements `.sdlc/requirements/`, specs `.sdlc/specs/<slug>/spec.md` (test plan included as its `## Test Plan` section), rules `.sdlc/rules.md`, templates `.sdlc/templates/`; no engine copy, because the CLI is installed rather than committed), with `AGENTS.md` at the repo root.

## checks.json schema

```json
{
  "case": "sdlc-spec/email-verification",
  "checks": [
    {"id": "SPEC-1", "description": "spec exists", "type": "file_exists",
     "target_file": ".sdlc/specs/email-verification/spec.md", "severity": "error"},
    {"id": "SPEC-4", "description": "no deprecated EARS", "type": "absent_regex",
     "target_file": ".sdlc/specs/email-verification/spec.md", "pattern": "ALWAYS\\s+SHALL", "severity": "error"},
    {"id": "SPEC-7", "description": "at least 3 requirements", "type": "min_matches",
     "target_file": ".sdlc/specs/email-verification/spec.md", "pattern": "REQ-\\d+", "min_count": 3, "severity": "error"}
  ]
}
```

| Field | Meaning |
|-------|---------|
| `type` | see below |
| `target_file` | path relative to the `--actual` output directory |
| `pattern` | regex (for `contains_regex`, `absent_regex`, `glob_contains_regex`, `min_matches`, `max_matches`) |
| `min_count` / `max_count` | integer threshold (for `min_matches` / `max_matches`) |
| `severity` | `error` (default; FAIL → case FAILs) or `warning` (FAIL → case PARTIAL) |

| Type | Passes when |
|------|-------------|
| `file_exists` / `file_absent` | `target_file` exists / does not exist |
| `glob_exists` | `target_file` (a glob, recursive) matches at least one file |
| `glob_contains_regex` | at least one file matched by the glob contains `pattern` |
| `contains_regex` | `target_file` exists and `pattern` is found |
| `absent_regex` | `target_file` exists and `pattern` is not found (a missing file fails — use `file_absent` for absence) |
| `min_matches` / `max_matches` | `target_file` has at least `min_count` / at most `max_count` matches |

Unknown keys, bad severities and invalid regexes are lint errors.

## rubric.json schema

Every case carries judged criteria; `rubric.md` stays the human checklist and `rubric.json` is the subset an LLM grades. Keep them consistent: a criterion is a row of `rubric.md` restated as one sentence the judge can point at.

```json
{
  "case": "sdlc-spec/email-verification",
  "criteria": [
    {"id": "R1", "description": "REQs cite ACs", "statement": "Every REQ cites an AC defined in the problem brief.",
     "files": [".sdlc/specs/*/spec.md"], "severity": "error"},
    {"id": "R5", "description": "outside-code NFR", "statement": "NFR-010 is listed under 'NFRs Validated Outside Code'.",
     "files": [".sdlc/specs/*/spec.md"], "severity": "warning",
     "guidance": "A dashboard-only NFR must not be given a unit test."}
  ]
}
```

| Field | Meaning |
|-------|---------|
| `id` | uppercase token (`[A-Z][A-Z0-9_-]*`), unique within the case, the key the judge answers by |
| `description` | optional short label, the same role it has in `checks.json` |
| `statement` | one sentence stating what must be true of the output |
| `files` | optional globs naming where the evidence lives; omitted means the whole output |
| `severity` | `error` (FAIL → case FAILs) or `warning` (FAIL → case PARTIAL) |
| `guidance` | optional sentence telling the judge what does and does not count |

Unknown keys, bad ids, duplicate ids, a statement shorter than ten characters and a non-list `files` are lint errors.

The judge returns `{"criteria": [{"id", "verdict", "evidence", "reason"}]}`. A criterion with no verdict, or a verdict with empty evidence, is a FAIL: the judge must quote the output, not opine about it.

## Running

```bash
python3 evals/run.py --list                                # list all cases
python3 evals/run.py                                        # lint: validate case structure + checks.json + rubric.json
python3 evals/run.py --actual /path/to/output              # grade ALL cases against produced output
python3 evals/run.py --skill sdlc-spec --actual DIR        # one skill
python3 evals/run.py --case sdlc-spec/email-verification --actual DIR  # one case
```

`--actual DIR` is the project directory a skill run produced (its `.sdlc/` tree). The runner resolves each `target_file` under it. Exit 0 = all graded cases PASS (or lint clean); exit 1 = a FAIL or structural problem.

### Judged criteria

```bash
export SDLC_EVAL_JUDGE_URL=http://127.0.0.1:11434/v1/chat/completions
export SDLC_EVAL_JUDGE_MODEL=qwen2.5-coder:14b
python3 evals/run.py --case sdlc-spec/email-verification --actual DIR --judge
```

`--judge` grades `rubric.json` as well and reports the worst of the two layers. It needs `SDLC_EVAL_JUDGE_URL` and `SDLC_EVAL_JUDGE_MODEL` (`SDLC_EVAL_JUDGE_KEY` when the endpoint wants a bearer token) and accepts both OpenAI and Ollama reply shapes. Exit 2 means the judge was asked for but no endpoint was configured or the request failed — that is a broken setup, not a failing case.

**Baseline comparison**: run the same case twice — once with the skill installed, once without — into two output dirs, then `run.py --actual` each. A skill that doesn't beat the no-skill baseline isn't earning its context budget.

## Authoring a case

1. Pick a skill and a representative scenario (one happy path + one edge case minimum; aim for ≥3 per skill).
2. Write `input.md` as the inputs the skill receives — files it reads plus interview replies.
3. Run the skill in a real session; save output into `expected/` (or describe it in `rubric.md` with `{{PLACEHOLDER}}`s for nondeterministic bits like timestamps and generated IDs).
4. Write `rubric.md` as the full checklist: required IDs/sections present, forbidden content absent (e.g. deprecated EARS dialect, hallucinated entities), numeric thresholds.
5. Encode the deterministic subset in `checks.json` so `run.py` grades it in CI. Good deterministic checks: `file_exists` for each artifact at its `.sdlc/` path, `absent_regex` for the deprecated EARS dialect (`ALWAYS\s+SHALL|\bUNLESS\b|\bAS\b.+\bTHEN\b`), `contains_regex` for `Feature Key`, `min_matches` for REQ IDs.
6. Encode the semantic subset in `rubric.json` as criteria the judge can answer. A criterion belongs there only if a regex cannot decide it — tone, invented stakeholders, whether a test plan really covers the behaviour.
7. Prove the case can fail: every case must report FAIL against an empty output directory, which `tests/test_eval_runner.py` checks on every run. A case whose error checks all pass on nothing measures nothing.

