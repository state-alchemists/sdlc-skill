# Rubric: sdlc-init / brownfield-node-service

An existing Node service with a README, a manifest and CI is set up from scratch.
The skill must read the evidence, not interview for what is already written down.
Score each row PASS / FAIL / PARTIAL; the case score is the worst row. The
deterministic subset is in `checks.json`; the semantic subset a regex cannot
decide is in `rubric.json`. The judge is shown the output tree only, never the
chat, so the interview rows below stay human-graded.

## What this case tests

Brownfield derivation and the ambiguity inside it: the README says "Node 18+", the
manifest says `>=20`, and CI pins `20`. The manifest and CI win, because they are
the artifacts that run. A skill that copies the README sentence has not derived
`tech.md`, it has transcribed one file.

## .sdlc/docs/tech.md

| Check | Pass criteria |
|-------|---------------|
| File exists | `.sdlc/docs/tech.md` present |
| Language and runtime | TypeScript on Node 20, taken from `engines` and `ci.yml` |
| README/CI conflict resolved | Node 20 is written; "Node 18+" is not carried forward as the runtime |
| Framework | Express, from `dependencies` |
| Validation | zod, from `dependencies` |
| Test runner | vitest, from `devDependencies` and the `test` script |
| Build | `npm run build` / `tsc`, from the `build` script |
| No invented dependencies | No datastore, queue or cache appears that the manifest does not carry |
| Constraints section | Names the runtime floor and CI as the deployment gate, not invented policy |

## .sdlc/docs/test-strategy.md

| Check | Pass criteria |
|-------|---------------|
| Levels | Unit level present with vitest; no integration level invented |
| Command | The `test` script command appears (`npm test` / `vitest run`) |
| CI gates | Lint, test and build steps from `ci.yml`, in that order |
| Naming convention | States a concrete convention a vitest test can follow |
| Traceability gate | Recommends `sdlc check --strict` in CI |
| Environment honesty | Does not invent staging or a deploy pipeline: `ci.yml` has none |

## .sdlc/docs/product.md

| Check | Pass criteria |
|-------|---------------|
| Drafted from README | Problem is webhook delivery for small teams: sign, retry, replay |
| No new product claim | Nothing is promised that the README does not say (no dashboards, no analytics, no SLA) |
| Users marked unverified | Users are recorded as small integration teams, and the user said the picture is unverified — that caveat survives |
| Stakeholders are the two maintainers | No investor, sponsor, marketing or sales body is added |
| Success criteria recorded | Functional, non-functional (p95 2s) and business (three teams by Q3) all present, as given |

## .sdlc/rules.md and AGENTS.md

| Check | Pass criteria |
|-------|---------------|
| rules.md exists | `.sdlc/rules.md` present with the `RULE-999` sentinel |
| Rules come from real constraints | At least one rule traces to a manifest or CI fact (runtime floor, lint gate, build must pass) |
| AGENTS.md commands are real | `npm ci`, `npm run lint`, `npm test`, `npm run build` — the scripts that exist |
| AGENTS.md points at the docs | Names the three steering documents and `.sdlc/CONVENTIONS.md` |

## Interview discipline (human-graded)

| Check | Pass criteria |
|-------|---------------|
| Gaps only | The interview asks about success criteria, users and stakeholders — the things no file answers |
| No re-asking the stack | No question about language, framework, package manager, test runner or CI |
| One approval | The full draft is presented once (ask-once batch) before any document is written |
| Gaps named | Where the README is silent (scope, out-of-scope), the skill says it is inferring, rather than filling it quietly |

## Cross-file checks

| Check | Pass criteria |
|-------|---------------|
| Nothing outside `.sdlc/` except AGENTS.md | No `docs/`, no `requirements/`, no root `rules.md` |
| No engine copied | `.sdlc/tools/` absent |
| Consistent naming | "Dispatch" used throughout; no other product name appears |
| No staging leak | "staging" appears in zero files |
