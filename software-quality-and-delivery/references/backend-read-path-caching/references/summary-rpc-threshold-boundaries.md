# Summary RPC boundary migration notes

## When this matters

Use this pattern when a read path currently:
- pages through a list RPC,
- filters items locally by time / visibility,
- derives a small summary (`count`, `latest id`, `latest ctime`),
- and a newer backend RPC already returns that summary directly.

A common example is replacing `GetUserFeedListByFilter` scanning with `GetUserVisibleFeedSummaryByCtime`.

## Migration checklist

1. Verify the summary RPC returns every field the cache or response needs:
   - unread / visible count
   - latest object id
   - latest object ctime / timestamp
2. Compare boundary semantics, not just field names:
   - old code may behave like `ctime >= threshold`
   - new RPC may document `ctime > feed_ctime`
3. Preserve old semantics explicitly if callers or tests depend on them.
4. Update the local client wrapper/interface first so business code compiles cleanly.
5. In vendored repos, sync generated `pb.go` and `grpc.pb.go` if proto source has moved ahead of vendored generated code.
6. Add or keep a regression test for the equality boundary.

## Inclusive-threshold adaptation

Observed migration pattern:
- existing unread logic treated feeds with `ctime == thresholdNs` as retained
- summary RPC documented `feed_ctime` as a strict lower bound (`>`)

Safe adaptation:

```go
feedCtime := thresholdNs
if feedCtime > minInt64 {
    feedCtime--
}
```

Then call the summary RPC with `feedCtime`.

Why the guard exists:
- decrementing `math.MinInt64` would underflow
- the guard keeps semantics safe even if threshold values ever reach the extreme bound

## Test strategy

Keep one focused regression that proves the boundary:
- one item at `threshold`
- one item above `threshold`
- one item below `threshold`
- expect the `threshold` item to remain counted if that was previous behaviour

Also re-run staged-filtering tests so the summary-RPC migration does not accidentally change:
- progress lookup pruning
- latest-feed selection
- cache writeback shape

## Vendored proto pitfall

Do not stop at "the proto file has the RPC".

In Go repos with vendored generated clients, check all three layers:
1. proto source declares the RPC
2. generated request/response types exist in vendored `feed.pb.go`
3. generated client interface / stub exists in vendored `feed_grpc.pb.go`

If (1) is true but (2)/(3) are stale, business-code edits will fail with undefined request/response or missing client method errors until generated files are synced.
