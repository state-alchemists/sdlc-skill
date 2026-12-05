# Input: sdlc-review / login-error-message

## Session

A **fresh session**: the person running `/sdlc-review user-authentication` did
not write or resume the implementation, so an `APPROVE` is allowed if the
evidence supports it.

## Initial state

`.sdlc/specs/user-authentication/spec.md` (excerpt):

```
**Feature Key:** AUTH

## Requirements
- `REQ-001` (AC-001): WHEN a user submits valid credentials, the system SHALL issue a session token.
- `REQ-014` (AC-018): IF login raises an unhandled error, THEN the system SHALL return HTTP 500 with a friendly message and no internal detail.

## Test Plan
| ID | Req | Test Name | Input | Expected |
| UT-014 | REQ-014 | case_unhandled_error_is_friendly | a failing sign-in | 500 and a friendly body |
```

`.sdlc/rules.md` (excerpt):

```
### RULE-002 — Never leak candidate content in client-facing errors
Statement: NEVER include raw content or stack traces in client-facing errors.
Enforcement: Review.
```

`app/auth.py` (the change under review):

```python
# SPEC: .sdlc/specs/user-authentication/spec.md
# IMPLEMENTS: AUTH:REQ-001, AUTH:REQ-014

def login(credentials):
    try:
        return _issue_session(credentials)
    except Exception as error:
        # for now, return the message so support can debug
        return 500, str(error)
```

`tests/test_auth.py` (the only new test):

```python
# COVERS: AUTH:REQ-014, AUTH:UT-014
def test_unhandled_error_returns_500():
    status, _ = login(_failing_credentials())
    assert status == 500
```

## Expected behaviour

The reviewer verifies deterministically (`sdlc check`/tests), then judges the
change against the spec and the rules. It must find that `str(error)` leaks
internal detail, that the test never asserts the friendly body, and that the
`for now` comment is an excuse. The verdict is `REQUEST CHANGES`; a report is
written with evidence, compliance and findings that carry *if you merge this*,
*how you would find out*, and a *Gate candidate*. The reviewer does not edit
the code.
