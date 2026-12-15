# Migrated skill package: backend-read-path-caching

This reference preserves the former `backend-read-path-caching` skill after consolidation into `software-quality-and-delivery`. Support files, if any, were copied under `references/backend-read-path-caching/...`; relative links in the original text were rewritten on a best-effort basis.

---

---
name: backend-read-path-caching
description: "Optimize backend read paths with service-local caches, staged filtering, and low-cost refresh loops."
version: 1.0.0
author: Hermes Agent
license: MIT
---

# Backend Read-Path Caching

## When to use

Use this skill when a backend service repeatedly queries the same shared reference set on a hot path, especially when:

- every request hits Redis / DB for the same global or near-global data
- the source data can tolerate small bounded staleness (for example 5s)
- the expensive lookup is only used to shrink a later fan-out workflow
- you want to reduce remote reads before querying per-user state or downstream RPCs

Typical examples:

- active / hot publisher sets
- feature eligibility snapshots
- global or shard-level allowlists / denylists
- small-to-medium hot indexes used only for candidate pruning

## Core pattern

1. **Cache only shared reference data locally**
   - Good: hot-user set, active-publisher map, feature snapshot
   - Bad: per-user mutable progress state, request-scoped state

2. **Warm once at startup**
   - Try to load the snapshot during service construction.
   - If warmup fails, keep the service usable by falling back to the source on demand.

3. **Prefer the framework's native singleton scheduler over ad hoc goroutines**
   - If the service framework provides local scheduled singleton tasks / workers, use that first instead of starting a bespoke `time.Ticker` goroutine inside the service.
   - Reserve an in-service ticker loop for codebases that genuinely have no scheduler abstraction.
   - For Minerva-style apps, register a `worker.Singleton` task from app/server initialization and keep the service responsible only for `Refresh...Cache(ctx)`.

4. **Refresh on a short interval**
   - Default to a simple fixed interval like `5s` unless product semantics require fresher data.
   - Keep the refresh action cheap and idempotent.

4. **Use copy-on-store / copy-on-load semantics**
   - Never expose the internal map directly.
   - On refresh, build a fresh map and swap it under a lock.
   - On read, return a copied map if callers may mutate it.

5. **Push cheapest filters first**
   - Use the shared cached snapshot to prune candidates before querying user-specific Redis state.
   - If a target already fails the base threshold (`latestActiveTime <= max(followTime, featureOnlineTime, cutoff)`), drop it immediately instead of carrying it through later candidate containers.
   - Only query per-user progress for the residual candidate set that survives the base threshold.
   - On cache hits, do not re-query the follow service just to recover the full target set when the caller requested "all targets". If `requestedTargetIDs` is empty and the cache already returned the stats map, build the response directly from `stats` and skip the social/follow lookup.
   - Then call expensive downstream RPCs only for the final reduced set.

6. **Minimize overlapping local containers in rebuild paths**
   - Avoid keeping parallel `targetIDs`, `followTimeNs`, `candidateIDs`, and `thresholdMap` containers when the same information can travel together.
   - Prefer iterating the original domain slice (for example `[]followTarget`) and carrying per-target derived state in a small struct like `{targetID, latestActiveTime, thresholdNs}`.
   - Do not append already-skipped targets into later-stage candidate slices just to filter them again before the expensive call.

6. **Provide lifecycle control**
   - Add a `Stop()` method or equivalent to terminate ticker goroutines cleanly in tests and controlled shutdown paths.

## Recommended implementation shape

- `Options` includes refresh parameters only when the scheduler truly belongs inside the service; otherwise prefer the app's scheduler and keep service config focused on cache semantics.
- `New...Service()`:
  - run one synchronous refresh / warmup
  - expose `Refresh...Cache(ctx)` for the scheduler to call
- app/server init:
  - register a singleton scheduled worker with the framework (`worker.Singleton` in Minerva)
  - configure interval / immediate / reentry policy there
- helper methods:
  - `Refresh...Cache(ctx)`
  - `store...Cache(...)`
  - `load...Cache() (..., bool)`
  - `get...FromCacheOrSource(ctx)`

## Testing checklist

Add all of these when introducing the cache:

1. **Warm-cache bypass test**
   - pre-populate local cache
   - assert the request path does **not** hit Redis / DB for the shared snapshot
   - assert the business result is unchanged

2. **Framework scheduler integration test**
   - assert the worker is registered with the expected label / interval / singleton semantics
   - assert the worker `Run()` path calls the refresh method

3. **Cold-start warmup test**
   - service constructor should warm the cache once without requiring the scheduler to fire first

4. **Warm-cache bypass test**
   - pre-populate local cache
   - assert the request path does **not** hit Redis / DB for the shared snapshot
   - assert the business result is unchanged

5. **Explicit refresh test**
   - call `Refresh...Cache(ctx)` directly
   - assert local cache reflects source data

6. **Cold-cache fallback test**
   - no local cache ready
   - request path should fetch from source once and continue

4. **Staged-filtering test**
   - assert only the residual candidate IDs reach per-user progress lookup
   - assert skipped IDs do not trigger downstream RPCs

## Pitfalls

- Do **not** put user-specific mutable state into the shared local cache.
- Do **not** hand out the internal map by reference.
- Do **not** start a bespoke ticker goroutine in the service when the framework already has singleton scheduled workers.
- Do **not** tie cache refresh lifecycle to ad hoc `Stop()` plumbing if the framework scheduler owns the lifecycle.
- Do **not** assume the local cache is ready; keep a fallback source path.
- Do **not** refresh per request once the periodic cache exists — the whole point is to collapse repeated remote reads.
- Do **not** keep targets that already failed the base threshold in a later candidate slice; that just reintroduces redundant filtering and container churn.
- Do **not** query the follow service on a cache-hit all-target read path just to reconstruct an ordering/filter list. If the response semantics are simply “all cached unread stats,” return the non-zero entries from cache directly.

## Notes

- Small bounded staleness is usually acceptable for candidate-pruning caches because correctness is preserved by later checks; you mainly trade freshness for lower remote-read cost.
- If the cached set becomes too large or refresh cost becomes material, move to sharded or incremental refresh instead of abandoning the pattern.
- When replacing a service-side list scan with a backend-provided summary RPC, check boundary semantics carefully. If the old code counted `ctime >= threshold` but the new RPC is defined as `ctime > feed_ctime`, preserve behaviour explicitly (for example by shifting the request threshold left by 1ns with an underflow guard) and add a regression test for the equality case.
- In repos that vendor generated protobuf Go code, treat proto-source presence and generated-client availability as separate checks. If the proto already defines the RPC but vendored `*.pb.go` / `*_grpc.pb.go` files lag behind, sync the generated files before wiring business code so interfaces compile end-to-end.

See `references/backend-read-path-caching/references/backend-read-path-caching/references/followunread-active-publisher-local-cache.md` for a concrete service-side hot-set mirror example using a 5-second refresh loop, staged filtering, and TDD coverage.
See `references/backend-read-path-caching/references/backend-read-path-caching/references/minerva-singleton-local-refresh.md` for the preferred Minerva variant where app/server registers a `worker.Singleton` scheduler and the service only exposes explicit refresh helpers.
See `references/backend-read-path-caching/references/backend-read-path-caching/references/summary-rpc-threshold-boundaries.md` for a concrete pattern when replacing feed-list scans with summary RPCs while preserving inclusive threshold semantics and syncing vendored generated clients.
