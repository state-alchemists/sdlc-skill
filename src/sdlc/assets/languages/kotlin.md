# Kotlin Best Practices

## Manifest & Layout
- **Manifest:** `build.gradle.kts`, `settings.gradle.kts`.
- **Layout:** `src/main/kotlin/<package>/` grouped by domain; `src/test/kotlin/<package>/` mirroring source packages.

## Idioms
- **`val` by default** and immutable collections (`List`, `Map`, `Set`) at API boundaries.
- **`data class`** for values, **`sealed interface`/`sealed class`** for exhaustive `when` states.
- **Structured concurrency** (`coroutineScope`, `withContext`, injected `CoroutineDispatcher`); avoid `GlobalScope`.
- **Safe calls (`?.`) and Elvis (`?:`)** instead of `!!`.

## Common Anti-Patterns
- Non-null assertions (`!!`) in production code.
- `runBlocking` inside suspending functions or request threads.
- Catching `CancellationException` inside coroutines without rethrowing.
- Deeply nested scope functions (`let`/`apply`/`also` chains) that obscure receivers.

## Naming & Complexity Notes
- `camelCase` for functions/properties, `PascalCase` for classes/objects, `UPPER_CASE` for compile-time `const val`.
- Standard methods (`toString`, `equals`, `hashCode`, `copy`, `invoke`, `compareTo`) are idiomatic exemptions.

## Canonical Verify Sequence
```bash
./gradlew ktlintCheck detekt test
```
