# Input: sdlc-init / brownfield-node-service

## Initial state

An existing TypeScript service, working and tested. No `.sdlc/`, no legacy SDLC
artifacts: a first run on a brownfield repo, so Phase 3b — derive from the
evidence, interview the gaps.

## README.md

```md
# Dispatch
Webhook delivery for small teams. Point a source at Dispatch and it signs, retries
and replays outbound webhooks, so your integration code stays small.
Requires Node 18+. Run: npm ci && npm run dev. Test: npm test.
```

## package.json

```json
{"name": "dispatch", "engines": {"node": ">=20"},
 "scripts": {"dev": "tsx watch src/server.ts", "build": "tsc -p tsconfig.json",
             "lint": "eslint .", "test": "vitest run"},
 "dependencies": {"express": "^4.19.2", "zod": "^3.23.8"},
 "devDependencies": {"typescript": "^5.4.5", "vitest": "^1.6.0", "eslint": "^9.3.0"}}
```

## .github/workflows/ci.yml

```yaml
on: [push, pull_request]
jobs: {build: {steps: [
  {uses: actions/setup-node@v4, with: {node-version: 20}},
  {run: npm ci}, {run: npm run lint}, {run: npm test}, {run: npm run build}]}}
```

Source: `src/server.ts` (Express), `src/deliveries.ts` (retry, signature),
`src/schema.ts` (zod), `tests/deliveries.test.ts`.

## The user's words

> "Set this project up for sdlc."

- **Success:** functional = retried with backoff to a final status; non-functional
  = p95 delivery under 2s; business = three paying teams by Q3.
- **Users:** "Small integration teams, two to ten engineers. I have not talked to
  anyone outside our two design partners; treat the user picture as unverified."
- **Stakeholders:** "Just the two maintainers, me and Priya. Nobody else."
- **Stack:** "Don't ask — it is all in package.json and ci.yml. Where the README
  says Node 18, trust the manifest and CI: we run 20."
