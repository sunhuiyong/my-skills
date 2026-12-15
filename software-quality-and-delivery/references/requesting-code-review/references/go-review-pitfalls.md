# Go review pitfalls: Redis Lua, Wire DI, named returns

Use this when reviewing Go backend changes that touch Redis Lua scripts, Wire dependency injection, or MQ / callback error paths.

## 1. Redis Lua + int64 nanosecond timestamps

### What to flag
- `tonumber()` on nanosecond timestamps passed from Go as strings
- `tostring()` after numeric conversion before writing back to Redis
- equality / monotonic comparisons performed on Lua numbers for UnixNano values

### Why
Current Unix nanosecond timestamps exceed the exact integer range of Lua/Redis double-backed numbers. Converting them can silently round or emit scientific notation, which later breaks Go `ParseInt` reads or compare-and-set logic.

### Preferred pattern
- Store nanosecond timestamps in Redis as raw decimal strings
- Compare them in Lua using:
  - string length first
  - lexicographic order second
- Keep numeric conversion only for bounded values like TTL seconds or second-level ZSET scores
- For cleanup logic, derive second precision from the string without converting the full nanosecond value first

### Review checklist
- HASH fields containing ns timestamps remain raw strings end-to-end
- ZSET scores use seconds, not nanos
- compare-and-delete logic compares expected ns string exactly
- tests include realistic current nanosecond values, not only tiny toy integers

## 2. Wire DI: field exists but provider is not injected

### What to flag
- An `Options` or config struct gets a new dependency field
- `initApp` or runtime registration uses that field conditionally
- but `ProviderSet` does not include the constructor, so generated `wire_gen.go` never fills it

### Review checklist
- constructor added to `ProviderSet`
- `wire` re-run after the change
- generated `wire_gen.go` shows the constructed dependency assigned into the options struct
- integration test verifies runtime registration, not just constructor behavior

## 3. Named return errors swallowed accidentally

### What to flag
Functions shaped like:

```go
func (...) (err error) {
    ...
    err = doThing()
    if err != nil {
        return nil
    }
}
```

### Why
In a named-return function, `return nil` overwrites the live error state. Deferred logging often then reports a success path even though the operation failed.

### Preferred pattern
- return `err` directly on failure
- let deferred loggers inspect the real named return value
- add a test that forces the dependency to fail and asserts the caller receives a non-nil error

## 4. Good targeted regression tests for these cases
- Lua scripts: assert the script source does not use forbidden numeric conversions on ns timestamps
- MQ / callback code: dependency returns error -> public method must return that exact error
- Wire / worker registration: verify generated injection and runtime registration both happen
