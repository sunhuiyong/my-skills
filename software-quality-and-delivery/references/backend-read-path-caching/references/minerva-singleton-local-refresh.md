# Followunread active-publisher local cache with Minerva singleton worker

Use this pattern when a service repeatedly reads a shared hot-set from Redis just to prune later per-user work.

## Concrete shape used here

- Redis remains the source of truth for active publishers.
- Service keeps an in-memory `map[uint32]int64` snapshot.
- Service exposes `RefreshLocalActivePublisherCache(ctx)` and cache access helpers.
- `NewServerService()` performs one synchronous warmup.
- App/server layer registers a Minerva local singleton task:
  - embeds `worker.Singleton`
  - `worker.Label("followunread_active_publisher_refresh")`
  - `worker.Interval(5 * time.Second)`
  - `worker.Immediately(false)`
  - `worker.IgnoreReentry(true)`

## Division of responsibility

- **Service layer**: cache data structure, warmup, refresh logic, cache reads, fallback reads.
- **App/server layer**: task registration and scheduler policy.

That split keeps the service testable and avoids hidden goroutine lifecycle inside business logic.

## Request-path staging

1. Read local active-publisher cache.
2. Intersect with follow targets.
3. Pre-filter by `max(followTime, featureOnlineTime, cutoff)`.
4. Only then query read-progress Redis for residual candidates.
5. Only then call feed RPCs for final survivors.

## Test ideas

- worker registration test checks label / interval / singleton config
- worker run test checks refresh method hits Redis source
- service warm-cache bypass test proves request path does not re-read Redis snapshot
- explicit refresh test proves cache updates correctly
- constructor warmup should not break unrelated tests; stubs for the shared snapshot source should return `nil, nil` rather than panic if warmup is allowed

## Practical lesson

If a framework-native scheduler exists, prefer it over a hand-rolled ticker goroutine even for a simple 5-second refresh. The scheduler-owned form is easier to reason about, easier to test at the integration boundary, and matches how the rest of the service boots and runs.
