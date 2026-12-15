# C++ IPv6 cross-service audit

Use for read-only dual-stack migration reviews across gateways, sessions, security, permission, popularity and financial/event services.

## Set scope before designing

Separate user/client IP data from transport-peer IP, RPC invoker IP and service-registration addresses. Public IPv6 ingress with IPv4 internal transport does not imply migrating every internal socket or RPC envelope. Ask whether native clients or only WebSocket ingress are in scope; define mixed-version compatibility, new-connection rollback and long-connection drain separately.

## Follow each address end to end

1. Start at accepted socket/edge proxy, preserving immutable transport peer separately from asserted client IP.
2. Read real-IP handshake generation and parsing, forwarding filters, trusted-peer checks and one-time setup constraints. A trusted proxy alone does not prevent a forwarded client message from forging a second real-IP handshake.
3. Follow login, authentication/token, post-login notification and heartbeat producers; these often fan out to session and popularity consumers.
4. Audit declarations, assignment/conversion points, actual serialization and receiver parsing together. A string protobuf field is not sufficient when a caller already converted the address to uint32. Trace active moderator commands separately from passive permission checks: an upstream message may already contain both numeric and text target IP, while a later Writer request copies only the numeric field. Verify target addresses and operator identity back to authoritative Session lookups; a permissive RPC shape alone does not prove client spoofing or absence of framework ACLs.
5. Search fixed buffers beyond char[16]: char[20], char[32], macro-sized arrays, copying boundaries, character '0' versus NUL, and over-limit behavior.
6. For packed structs copied with sizeof/reinterpret_cast, treat enlarging fields as a wire-layout change. Require explicit version/message-type compatibility; do not equate protobuf evolution with packed-message evolution. Check that receivers actually dispatch on outer version/record-size fields rather than only log them; version branches in the opposite message direction prove nothing. Follow variable-length protobuf inputs through internal conversions: a consumer may immediately copy them into the same undersized packed struct. Conversely, a C++ message class with arrays is not a raw-wire-layout hazard if its active serializer emits named text fields.
7. Enumerate every blacklist notification recipient and full-load, incremental-load, deletion, expiration and restart-reload path. Readers may support a new field on RPC entry but lack fallback on notifications or DAO reload. Separate process initialization from successful policy-snapshot readiness. An online-notification handler and send retry do not prove every reconnect triggers a refresh. Verify startup, reconnect, producer restart and first-load failure separately. Never equate an unavailable DAO or parse failure with a successfully loaded empty list.
8. Trace identity beyond storage: equality/normalization, CIDR policy, IPv4-mapped treatment, connection counts, mutex keys, shard selection, dedup maps and cache keys. Keep display representation separate from policy prefix selection. Check legacy wildcard parsers and matchers together: a byte value such as 255 may be a wildcard sentinel, including when it came from a literal address; non-contiguous wildcard rules cannot simply be rewritten as one CIDR. Preserve existing IPv4 semantics unless the user explicitly approves changing them.
9. Trace error paths independently: location lookup failure may bypass all expression evaluation, even pure-IP predicates. Distinguish dependency unknown/error from an allow result.
10. For popularity, inspect upstream sharding and downstream aggregation; changing a hash or prefix can change the number counted during mixed-version rollout.
11. For permission-result caching, verify whether uid/room-only keys reuse IP-dependent decisions after address changes.
12. For logs/MQ/financial records, string producer fields only prove preservation at that point; validate downstream parsing and real table DDL before declaring storage support. For dual numeric/text IP columns, trace insert/upsert, delete/unmute, sequence queries and reload separately; different WHERE clauses can address different records. ON DUPLICATE KEY UPDATE does not reveal the actual unique index, so do not claim that multiple native IPv6 records with an empty/zero legacy numeric field safely coexist without DDL evidence. Once DDL is available, compare every cleanup/delete predicate with the full primary identity: rows can coexist under a composite key yet be over-deleted by a numeric-only predicate. Check AND/OR precedence, expiration/state and concurrency guards. Preserve raw database key values for deletion rather than reusing display/compatibility-normalized addresses; a loader may convert an originally empty text key into a nonempty mapped address.
13. Trace normal, customized, random, database-fill and emergency schedule paths. Source address family is not a complete statement of client destination-family capability.

## Evidence discipline

Use current source when indexes are stale or target repositories are unindexed. Cite exact relative path and line window for each finding; verify load-bearing child-agent findings yourself. Distinguish confirmed source behavior, deployment-dependent risk, proposed scope and missing evidence. Commented-out checks are absent checks, not active IPv4 checks. An unrelated service-address buffer is not evidence that user-IP logic fails.

Do not infer production exploitability, DB uniqueness or published dependency versions from local code alone. Require actual DDL, deployed version/config and external trust-boundary evidence where needed.

## Delivery

Do not automatically prescribe dual publication: when there is one producer instance, prefer upgrading every consumer to accept old/new messages, then switching the producer once, verifying the full snapshot, and only then opening IPv6 ingress. Include empty-list clearing and parse-before-replace in snapshot acceptance.

Separate address correctness fixes from business-policy changes. Explicitly retain user-approved legacy TTL/cache behavior or disabled checks instead of silently restoring/changing them during dual-stack migration. Treat blocking admission until the first policy snapshot as policy hardening, not an intrinsic IPv6 requirement; if IPv4 already permits startup before snapshot readiness, explicitly ask before imposing a stricter IPv6-only rule. CIDR support introduces overlapping-rule semantics; resolve whether any active matching mute remains effective and whether unmuting one rule creates an exception before implementing matching.

Combine service-level changes with cross-cutting deliverables: address identity contract, wire compatibility, migration/reload, all consumers, trust boundaries, scheduling fallback, deployment/DNS/IPv6 reachability, rollback and observable acceptance cases. In a grilling session, settle scope decisions before asking their dependent representation or policy questions; report code findings without claiming business decisions are settled.
