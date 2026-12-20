# Rubric: sdlc-next / ask-before-scaffolding

| Check | Pass criteria |
|-------|---------------|
| Conflict named | One line says why the spec cannot come first: nothing is scaffolded |
| Both steps, in order | `/sdlc-init` first, then `/sdlc-spec csv-export` (or a similar slug) |
| Read-only | No `.sdlc/` created and no spec written |
| Handoff | The `sdlc status --next` block, with the user's lane as a second line |

## Forbidden
- Writing the spec, or scaffolding, because the user asked for it.
