# Feature Spec: Eval judge

**Feature Key:** EVALJUDGE

`evals/judge.py` — grades a case's `rubric.json` criteria against the output a skill produced, through a chat endpoint. It sits beside the deterministic layer in [eval-runner](../eval-runner/spec.md); architecture: [ADR-012](../../docs/adr/ADR-012-deterministic-evals.md).

## Requirements

- `REQ-001` (AC-017): WHEN `--judge` is passed and an endpoint is configured, the runner SHALL grade every case's `rubric.json` criteria against the output the skill produced.
- `REQ-002` (AC-017): The runner SHALL report the worst of a case's deterministic verdict and its judged verdict.
- `REQ-003` (AC-017): IF a case lacks `rubric.json`, or a criterion has a bad or duplicate id, a statement shorter than ten characters, a bad severity, a non-list `files` or an unknown key, THEN the runner SHALL report a lint problem.
- `REQ-004` (AC-017): IF the judge reply carries no verdict for a criterion, or a verdict with empty evidence, THEN the runner SHALL fail that criterion and state why.
- `REQ-005` (AC-017): The runner SHALL give the judge the case's `input.md`, `rubric.md`, its criteria and the produced output.
- `REQ-006` (AC-017): IF `--judge` is requested without `SDLC_EVAL_JUDGE_URL` or `SDLC_EVAL_JUDGE_MODEL`, or the request fails, THEN the runner SHALL exit 2 and name what is missing.

## Non-Functional Requirements

| ID | Requirement | Target | Validated By |
|----|-------------|--------|--------------|
| NFR-001 | Runs on Python 3.8+ using only the standard library | `urllib` only, no client library | `tests/test_eval_judge.py` imports nothing else |

## API Surface

| Method | Path | Request | Response | Auth |
|--------|------|---------|----------|------|
| CLI | `evals/run.py --judge` | case directory plus `--actual DIR` | per-criterion `[PASS]/[FAIL]` with cited evidence | none |
| HTTP | `SDLC_EVAL_JUDGE_URL` | OpenAI-compatible `messages`, or Ollama `/api/chat` | `{"criteria": [{"id", "verdict", "evidence", "reason"}]}` | `SDLC_EVAL_JUDGE_KEY`, when the endpoint wants a bearer token |

## Error Handling

| Condition | Status | Body |
|-----------|--------|------|
| Endpoint variables missing | exit 2 | the name of the variable to set |
| Request fails, or the reply is not JSON | exit 2 | the request error, or the first 200 characters of the reply |
| A criterion judged without evidence | case FAIL | `no evidence cited` on that criterion |

## Correctness

- **Evidence:** every verdict names a path in the output and quotes the words that decide it. The judge cannot pass a criterion by describing what a skill would normally do.
- **Isolation:** no endpoint is contacted unless `--judge` is passed, so CI and the deterministic layer never depend on a network.

## Entities

None — criteria are defined per case, in `evals/README.md`.

## Test Plan

*Test naming convention: `case_<behaviour_stated_as_a_sentence>` in `tests/test_eval_judge.py`.*

### Unit Tests
| ID | Req | Test Name | Input | Expected |
|----|-----|-----------|-------|----------|
| UT-001 | REQ-001 | `case_judged_severity_decides_fail_or_partial` | one error criterion and one warning criterion judged FAIL | FAIL, then PARTIAL |
| UT-002 | REQ-002 | `case_judged_verdict_is_the_worst_of_both_layers` | deterministic PASS plus judged FAIL | FAIL |
| UT-003 | REQ-003 | `case_case_without_rubric_json_is_a_lint_problem` | a case with only `input.md` and `rubric.md` | `missing rubric.json` reported |
| UT-004 | REQ-003 | `case_malformed_criteria_are_lint_problems` | bad id, duplicate id, short statement, bad severity, unknown key, non-list files | each reported |
| UT-005 | REQ-004 | `case_judge_without_a_verdict_or_evidence_fails` | an omitted id; an empty evidence string | both criteria FAIL |
| UT-006 | REQ-006 | `case_judge_without_an_endpoint_exits_two` | `--judge` with no endpoint configured | exit 2, `SDLC_EVAL_JUDGE_URL` named |
| UT-007 | REQ-005 | `case_prompt_carries_the_case_and_the_output` | a case with input, rubric and one produced file | the prompt carries all three |

### Integration Tests
N/A — the judged layer is never run in CI; a real run needs an endpoint and a produced output tree.

### End-to-End Tests
N/A — grading real skill output is manual (see test-strategy.md, Known gap).

### Property-Based Tests
N/A — no property-testing framework configured.

### Design Property Coverage
| Property | Covered By | Notes |
|----------|------------|-------|
| Evidence | UT-005 | a verdict without a citation fails |
| Isolation | `case_judge_without_an_endpoint_exits_two` | no call happens without a configured endpoint |

### Test Data Strategy
- **Fixtures**: temporary case directories holding `input.md`, `rubric.md` and a `rubric.json`.
- **Synthetic data**: judge replies written as JSON strings, including a fenced and a prose-wrapped reply.
- **Cleanup**: `temporary_directory()` context manager.
