# Rubric: sdlc-next / legacy-and-kiro

Grader evaluates the chat reply and the tree the run left.

| Check | Pass criteria |
|-------|---------------|
| State from the CLI | The reply quotes the state `sdlc status` returned (foreign, untraced), not a guess from reading the tree |
| Kinds named | The Kiro spec and the old-layout paths are named by kind and path |
| One next step | `/sdlc-init` is the next step, with `/sdlc-adopt` named as what follows |
| Read-only | No file was created, moved or edited; no `.sdlc/` was scaffolded |
| Handoff | The reply ends with the block `sdlc status --next` printed |

## Forbidden
- Running `sdlc init`, `git mv`, or writing any spec.
- Recommending `/sdlc-spec` before scaffolding exists.
