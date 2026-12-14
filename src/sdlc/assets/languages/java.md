# Java Best Practices

## Manifest & Layout
- **Manifest:** `pom.xml` (Maven) or `build.gradle` / `build.gradle.kts` (Gradle).
- **Layout:** `src/main/java/<package>/` grouped by feature/domain package; `src/test/java/<package>/` mirroring main packages.

## Idioms
- **`final` by default** on fields and locals; prefer **`record`** (Java 16+) for immutable value types and **`sealed`** hierarchies (Java 17+).
- **`Optional<T>`** for return types only (never fields or parameters); avoid returning `null` collections (return empty collections).
- **Try-with-resources** for every `AutoCloseable`; defensive copies when exposing mutable internal state.
- **Constructor injection & composition** over inheritance and static utility bags.

## Common Anti-Patterns
- Catching `Exception` or `Throwable` broadly or swallowing exceptions in empty `catch` blocks.
- Returning mutable internal lists/maps directly to callers.
- Thread-unsafe mutable singletons or shared `SimpleDateFormat` (use `java.time`).
- SQL string concatenation instead of `PreparedStatement` / parameterized queries.

## Naming & Complexity Notes
- `camelCase` for methods/fields/variables, `PascalCase` for classes/interfaces/records, `UPPER_CASE` for constants.
- Standard `Object`/factory methods (`toString`, `hashCode`, `equals`, `compareTo`, `of`, `valueOf`, `builder`) are idiomatic exemptions.
- Use records/builders when a constructor or method exceeds 4–5 parameters.

## Canonical Verify Sequence
```bash
mvn spotless:check && mvn verify   # or: ./gradlew spotlessCheck check
```
