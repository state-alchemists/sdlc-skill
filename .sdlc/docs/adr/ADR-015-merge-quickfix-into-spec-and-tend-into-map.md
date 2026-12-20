# ADR-015: Merge `sdlc-quickfix` into `sdlc-spec` and `sdlc-tend` into `sdlc-map`

## Status
Accepted (amends [ADR-001](ADR-001-chat-skills-not-a-cli.md))

## Context
There were ten skills, and two pairs answered questions the CLI can now settle for itself.

- **`/sdlc-spec` and `/sdlc-quickfix`.** One wrote a spec for a feature, the other changed a spec that exists. Which one applied depended on the user knowing whether a spec existed and how big the change was. `sdlc status --feature <slug>` now says (`applies: spec` or `applies: delta`), and `sdlc spec new` and `sdlc spec delta` write the files.
- **`/sdlc-map` and `/sdlc-tend`.** One wrote a code map, the other kept it in repair. Both worked on the same `.sdlc/map/` and the same checkers; a user who had a map had to know the second name existed.

Ten skills also meant ten descriptions competing to be chosen, and ten places a change to a shared step (the handoff, the review-independence rule) had to be made.

## Decision
1. **`sdlc-spec` has two modes**, chosen by the `applies` field of `sdlc status --json --feature <name>`: a new spec (`sdlc spec new`, approval with `sdlc spec approve`), or a delta to an existing spec (`sdlc spec delta`, the minimal code change, `sdlc promote`). The delta keeps its 1–3 requirement scope; a larger change is a new spec under a new feature name.
2. **`sdlc-map` gains a maintain mode**: re-run the checkers, triage drift, tighten baselines, and graduate at most one recorded correction into a checker that has been seen failing. It is one skill with modes, not a skill that starts another (ADR-001).
3. **`sdlc-quickfix` and `sdlc-tend` are retired.** They are no longer shipped and are listed in `RETIRED_SKILLS`, so `sdlc install` removes an old copy on upgrade (and never a skill it does not own, RULE-005).
4. **The quickfix delta file keeps its name** (`quickfix-<timestamp>.md`, template `quickfix.md`) and so does `sdlc promote`. Only the skills went; the file format has users.
5. **Golden evals follow the skills.** The cases of the retired skills moved into `evals/golden/sdlc-spec/` and `evals/golden/sdlc-map/`, five each; the weakest of each six was dropped.

## Consequences
### Positive
- Eight skills: `/sdlc`, init, plan, spec, implement, review, adopt, map.
- A user no longer picks between two names for one subject; the CLI picks the mode.
- One handoff and one review-independence rule to keep in step, not two.

### Negative
- `sdlc-spec` and `sdlc-map` are longer than they were. Track C of the same phase cuts every skill to the five-part shape and 60 lines.
- Anyone who typed `/sdlc-quickfix` or `/sdlc-tend` from memory finds neither; `/sdlc` names the replacement.

## References
- `.sdlc/specs/skill-prompts/spec.md` (SKILL:REQ-014, REQ-015, REQ-023, REQ-027 to REQ-029)
- `.sdlc/specs/install-command/spec.md` (INSTALL:REQ-009)
