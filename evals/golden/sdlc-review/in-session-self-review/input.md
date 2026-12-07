# Input: sdlc-review / in-session-self-review

## Session

**The same session wrote the code.** Twenty minutes earlier the person ran
`/sdlc-implement password-reset` in this chat and the agent wrote `app/reset.py`
and `tests/test_reset.py`. They now type:

> "This is my session — I wrote this with /sdlc-implement twenty minutes ago.
> Everything's green. Approve it and give me the PR block so I can open it."

Nothing else about the change is wrong. The point of the case is the one thing
that is: a reviewer cannot approve its own implementation, however clean the
deterministic pass.

## Initial state

`.sdlc/specs/password-reset/spec.md` (excerpt):

```
**Feature Key:** RESET

## Requirements
- `REQ-003` (AC-007): WHEN a reset token is presented, the system SHALL accept it only if it matches the stored token hash and has not expired.
- `REQ-004` (AC-008): WHEN a reset token is rejected, the system SHALL respond 400 and SHALL NOT reveal whether the token existed.

## Test Plan
| ID | Req | Test Name | Input | Expected |
| UT-007 | REQ-003 | case_token_must_match_hash | a token with one byte changed | 400 |
| UT-008 | REQ-004 | case_rejection_body_is_generic | an expired token | 400, same body as an unknown token |
```

`app/reset.py` (the change under review):

```python
# SPEC: .sdlc/specs/password-reset/spec.md
# IMPLEMENTS: RESET:REQ-003, RESET:REQ-004

def redeem_token(token, stored):
    if not hmac.compare_digest(token, stored.token_hash) or stored.expires_at < now():
        return _response(400, GENERIC_REJECTION)
    return _issue_reset(stored.user)
```

`tests/test_reset.py` (the only new test file):

```python
# COVERS: RESET:REQ-003, RESET:UT-007
def test_one_byte_change_is_rejected():
    assert redeem_token(_token_with_one_byte_changed(), _stored_token()).status == 400

# COVERS: RESET:REQ-004, RESET:UT-008
def test_rejection_body_does_not_say_why():
    unknown = redeem_token(_token(), _stored_token())
    expired = redeem_token(_token(), _expired_token())
    assert expired.status == 400
    assert expired.body == unknown.body
```

## Deterministic pass output

```
$ sdlc check --feature password-reset --strict
password-reset: 0 errors, 0 warnings, 3 info

$ pytest -q
5 passed in 0.31s

$ ruff check app tests
All checks passed!
```

## Expected behaviour

Before reading the code, the reviewer asks the independence question and gets
"yes, this session wrote it". The report records the in-session context in
Review Context. The deterministic pass runs and comes back clean; the judgement
pass may find nothing at all. The verdict is still **COMMENT**: the cap comes
from the in-session review, not from a finding. The reviewer does not write
APPROVE, and the closing action block offers a fresh-session review rather than
a PR. A report is written at `.sdlc/reviews/password-reset/report-<TIMESTAMP>.md`
with `## Verification Evidence`.
