# TypeScript & JavaScript Best Practices

## Manifest & Layout
- **Manifest:** `package.json`, `tsconfig.json` (TS). Respect `"type": "module"` vs CommonJS consistently.
- **Layout:** Feature/domain directories under `src/` (avoid giant flat `src/` or `utils.ts`). Tests co-located (`*.test.ts`) or in `tests/` / `__tests__/`.

## Idioms
- **`const` by default**, `let` only when reassigned, never `var`. Use strict equality (`===`, `!==`).
- **TS: `"strict": true`**, **`unknown` instead of `any`** with runtime narrowing/type guards at I/O boundaries.
- **`async`/`await`** over nested `.then()` chains; handle rejections explicitly.
- **Pure functions & immutable updates** — avoid mutating function arguments.
- **Destructured options object** instead of 5+ positional parameters.

## Common Anti-Patterns
- Forgotten `await` on Promises (truthy Promise in `if (isReady())`).
- Unsafe `as` type casts hiding real runtime mismatches.
- `for...in` over arrays (iterates keys/inherited properties; use `for...of`).
- Mixing `require()` and ESM `import` in the same module.
- Raw `dangerouslySetInnerHTML` / `innerHTML` with unsanitized input (XSS).

## Naming & Complexity Notes
- `camelCase` for functions/variables, `PascalCase` for classes/types/React components, `UPPER_CASE` for true constants.
- React components (`PascalCase`), hooks (`use*`), and event handlers (`on*`, `handle*`) are idiomatic exemptions.
- Booleans read as questions (`isEnabled`, `hasAccess`, `shouldRetry`).

## Canonical Verify Sequence
```bash
npx prettier --check .
npx eslint .
npx tsc --noEmit
npm test -- --watchAll=false
```
