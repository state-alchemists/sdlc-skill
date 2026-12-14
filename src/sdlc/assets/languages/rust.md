# Rust Best Practices

## Manifest & Layout
- **Manifest:** `Cargo.toml`, `Cargo.lock`.
- **Layout:** `src/lib.rs` / `src/main.rs` with submodules grouped by domain (`src/<domain>/mod.rs` or `src/<domain>.rs`). Unit tests inline (`#[cfg(test)] mod tests`); integration tests in `tests/`.

## Idioms
- **`Result<T, E>` and `Option<T>`** with `?` propagation; custom error enums (`thiserror`) in libraries, `anyhow` in binaries.
- **Borrow (`&T`, `&str`, `&[T]`) before cloning**; use newtypes (`struct UserId(u64)`) to enforce domain invariants at compile time.
- **Iterator chains** (`.iter().filter().map()`) over manual index loops; derive standard traits (`Debug`, `Clone`, `PartialEq`).
- **Document every `unsafe` block** with a `// SAFETY: ...` invariant explanation.

## Common Anti-Patterns
- `.unwrap()` / `.expect()` in production library or server paths.
- Cloning to silence the borrow checker instead of fixing ownership/borrowing boundaries.
- `.collect::<Vec<_>>().into_iter()` round trips.
- Ignoring `#[must_use]` results or using overly broad `pub` instead of `pub(crate)`.

## Naming & Complexity Notes
- `snake_case` for functions/modules/variables, `PascalCase` for types/traits/enums, `SCREAMING_SNAKE_CASE` for constants.
- Trait methods (`fmt`, `default`, `clone`, `eq`, `cmp`, `into`, `from`, `as_ref`, `deref`, `drop`, `next`) are idiomatic exemptions.
- Table-like `match` blocks can be cohesive; prefer `?` and combinators to keep nesting <= 3.

## Canonical Verify Sequence
```bash
cargo fmt --check
cargo clippy --all-targets -- -D warnings
cargo test
```
