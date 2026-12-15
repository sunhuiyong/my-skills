# Branch-grounded legacy service analysis

Use this playbook when the user asks how a feature works on a branch/tag/commit that is not the current checkout, especially in legacy C++ services where behavior spans RPC tasks, Redis Lua, MQ handlers, and client-facing query paths.

## Goal

Reconstruct the behavior of the requested revision without switching branches, disturbing uncommitted work, or accidentally mixing current-checkout code with target-branch code.

## Workflow

1. **Pin the evidence revision.** Resolve and report the exact commit (`git rev-parse <ref>` plus the latest commit metadata). Treat this revision—not the working tree—as the source of truth.
2. **Check project graph context, but verify branch alignment.** A Graphify/GitNexus index commonly reflects the current checkout. If it does not match the requested ref, use it only for orientation; verify every claim against target-ref source.
3. **Inspect target-ref files read-only.** Use `git ls-tree -r --name-only <ref>` to discover paths and `git show <ref>:<path>` to read content. Do not switch/reset/clean a dirty worktree merely to inspect another branch.
4. **Start from the public entry and trace both directions.** Follow RPC/API/MQ input into storage and settlement; then inspect query, login, response, or push paths that expose the resulting state.
5. **Trace scripts as first-class code.** For Redis-backed services, align the C++ `ARGV` construction with Lua argument parsing and inspect the exact atomic mutation/settlement conditions.
6. **Separate similarly named mechanisms.** Build a scope table when the code has room-level, user-level, role-level, or gift-scoped variants. Do not collapse them into one business feature merely because all bypass the same limit.
7. **Use history for intent, not current semantics.** `git log`, `git show <introducing-commit>`, and `git blame` can reveal the original business request and later rewrites. Final behavior must still be derived from the pinned target revision.
8. **State what is outside the repository.** If the service only exposes a capability and no trigger policy/caller exists in the inspected revision, say that the trigger belongs upstream rather than inventing an internal rule.

## Semantic checklist

For time-windowed or limit-bypass features, explicitly verify:

- Scope: global, room, user, user-room, role, gift/prop, or request mode.
- Activation interval, including equality at start/end boundaries in every path.
- Storage key, fields, TTL, overwrite/merge behavior, and revocation path.
- Whether data must be replicated across shards and why.
- What is bypassed versus what remains capped (daily limit, multiplier, max level, total cap, bonus pool).
- Whether bypassed amounts still update normal daily/accounting accumulators.
- Interaction order with additive/multiplicative buffs and special modes.
- Existing-entity and first-acquisition paths.
- Client/query representation, especially reuse of unrelated legacy flags.
- Failure aggregation for multi-shard fan-out and whether a later success can mask an earlier failure.
- Source of time (`request timestamp`, process clock, Redis/server clock) and clock-skew implications.

## Recommended explanation shape

1. One-sentence business meaning.
2. Distinguish all related mechanisms in a compact table.
3. Entry → storage → settlement → query/display flow.
4. Small formula or pseudocode for the decisive branch.
5. Precise remaining limits and post-window consequences.
6. Code-backed edge cases and implementation risks.
7. File/line references tied to the pinned revision.

## Pitfalls

- Reading same-named files from the current branch after the user explicitly requested `master`/another ref.
- Assuming “unlimited” removes every cap; often it removes only a daily quota.
- Assuming a room flag also changes the multiplier; limit and multiplier are usually orthogonal.
- Ignoring the query/display path, leaving unexplained how clients learn the state.
- Reporting commit intent as proof of current behavior.
- Treating a Redis TTL as the business expiration time when scripts also inspect explicit timestamps.
- Missing one-second boundary differences such as settlement using `<= end` while display uses `< end`.
