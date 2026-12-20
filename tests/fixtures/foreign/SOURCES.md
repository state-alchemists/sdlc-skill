# Foreign-layout fixtures

Real files from public repositories, copied byte for byte at the pinned commit. Nothing here was written for this repository. The tests in `tests/test_sdlc_status.py` read them to prove `sdlc status` recognises each layout.

| Layout | Repository | Commit | Licence | Files (relative to the fixture folder) |
|--------|------------|--------|---------|----------------------------------------|
| Kiro | https://github.com/sebsto/wispr | e759899129b4359b0e70a25cf0f6ac89226f8294 | Apache-2.0 | `.kiro/specs/aggregate-device-support/requirements.md` |
| Spec Kit | https://github.com/neo4j-labs/arrows.app | 391d8d3d967d8ca4c26d36decfaf9e618bbd388b | Apache-2.0 | `.specify/memory/constitution.md`, `specs/001-google-drive-auth-migration/{spec,plan,tasks}.md` |
| OpenSpec | https://github.com/Fission-AI/OpenSpec | b63cc4fb9a9c57b3685d2189113107eefca8ffcb | MIT | `openspec/specs/change-creation/spec.md` |

The legacy case is the Spec Kit `specs/` folder copied without `.specify/`.
