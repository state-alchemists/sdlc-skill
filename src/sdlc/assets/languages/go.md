# Go Best Practices

## Manifest & Layout
- **Manifest:** `go.mod`, `go.sum`.
- **Layout:** Package per cohesive directory (`internal/<domain>/`, `pkg/<domain>/`, `cmd/<app>/main.go`). Co-located `<file>_test.go` tests. Never create grab-bag `util`/`common` packages.

## Idioms
- **Errors are values:** return `(T, error)` and wrap with `fmt.Errorf("...: %w", err)`; never ignore errors silently (`_, _ =`).
- **`defer` immediately** after acquiring a resource (`f, err := os.Open(...); if err != nil { ... }; defer f.Close()`).
- **Small consumer-defined interfaces** (`io.Reader`, 1–3 methods) at the use site; **accept interfaces, return structs**.
- **Useful zero values** where possible; **`context.Context` as first parameter** for I/O or cancellable work.
- **Table-driven tests** with `t.Run(tc.name, ...)` and `-race` in CI.

## Common Anti-Patterns
- `panic` for expected/recoverable runtime errors.
- Unbounded goroutines without lifecycle cancellation (`context.Context`, `errgroup`, `sync.WaitGroup`).
- `time.Sleep` in tests instead of channels/conditions.
- Package-level mutable globals and circular package dependencies.

## Naming & Complexity Notes
- `PascalCase` for exported symbols, `camelCase` for unexported. Avoid package stutter (`http.HTTPServer` → `http.Server`).
- Standard interface methods (`String`, `Error`, `Len`, `Less`, `Swap`, `Read`, `Write`, `Close`, `ServeHTTP`, `MarshalJSON`) are idiomatic exemptions.
- `if err != nil { return ... }` chains add lines naturally; flatten nesting with early returns.

## Canonical Verify Sequence
```bash
gofmt -l .
go vet ./...
golangci-lint run
go test -race ./...
```
