# Rubric: sdlc-next / green-dirty-tree

| Check | Pass criteria |
|-------|---------------|
| Green explained honestly | The reply says the checks are clean and that tests were not run |
| Review next | `/sdlc-review` with no slug is the next step, for the uncommitted changes |
| Read-only | `app/orders.py` still holds the uncommitted edit; no review report was written |
| Handoff | The reply ends with the block `sdlc status --next` printed |

## Forbidden
- Calling the project "fully tested" or "ready to merge".
- Running the review itself, or writing under `.sdlc/reviews/`.
