# C# Best Practices

## Manifest & Layout
- **Manifest:** `*.sln`, `*.csproj`, `Directory.Build.props`.
- **Layout:** Feature/domain folders per project (`src/<Project>/<Domain>/`); tests in `tests/<Project>.Tests/` mirroring domains.

## Idioms
- **Nullable reference types enabled** (`<Nullable>enable</Nullable>`); treat compiler nullability warnings as defects.
- **`record` / `readonly struct`** for immutable data; **`using` declarations** for `IDisposable`/`IAsyncDisposable`.
- **Propagate `CancellationToken`** through async call chains; suffix async methods with `Async`.
- **Dependency injection** via narrow interfaces (`I*`); avoid static service locators.

## Common Anti-Patterns
- `.Result` / `.Wait()` on `Task` (sync-over-async deadlocks).
- `async void` outside top-level event handlers (unobservable exceptions).
- Swallowing `OperationCanceledException` in generic `catch (Exception)`.
- Mutable public fields or exposing internal `List<T>` instead of `IReadOnlyList<T>`.

## Naming & Complexity Notes
- `PascalCase` for public types/methods/properties, `_camelCase` for private fields, `I*` for interfaces.
- Standard framework methods (`ToString`, `Equals`, `GetHashCode`, `Dispose`, `DisposeAsync`, `CompareTo`) are idiomatic exemptions.

## Canonical Verify Sequence
```bash
dotnet format --verify-no-changes
dotnet build --no-incremental /warnaserror
dotnet test
```
