---
name: cpp-ipv6-rollout
description: "Use when planning C++ IPv6 rollout and rollback."
version: 1.0.0
author: Nous Research
license: MIT
metadata:
  hermes:
    tags: [cpp, ipv6, migration, rollout]
    related_skills: [gitnexus-exploring, grilling]
---

# C++ IPv6 rollout and compatibility

Use alongside source-grounded code exploration when reviewing a dual-stack migration, its release order, or its missing acceptance criteria. This skill records reusable procedures, not a project's current rollout status.

## Set the boundary

- Distinguish public IPv6 ingress, the user's true address, the immutable transport peer, RPC invoker addresses, and service-registration addresses. Public IPv6 can coexist with IPv4 internal transport.
- Preserve established IPv4 matching and cache policy unless the user approves changing it. Do not make an IPv6 migration an implicit business-policy rewrite.
- Separate canonical user-address text from address/CIDR rule identities. Obtain approval before changing stored rule syntax or cache invalidation behavior.
- Treat IPv4-mapped addresses as IPv4 at the agreed business identity boundary, but inspect historical mapped storage keys before changing them.

## Release the compatibility baseline first

- Upgrade every required consumer before switching producers or admitting real IPv6 users. Mixed-version rollout need not mean old consumers must process unsupported IPv6 payloads.
- Establish a baseline that can process IPv6 protocols and persisted data with IPv6 admission disabled. After enabling traffic, do not call an IPv4-only release a safe rollback merely because new IPv6 connections are disabled.
- Separate stopping admission, draining existing connections, and retaining compatibility with stored/queued IPv6 data.

## Single-publisher list migration

- If there is one publisher instance, upgrade all active receivers to accept old and new messages, then switch the publisher once to the new full-snapshot protocol. Do not introduce dual publishing solely for migration.
- Make the new snapshot capable of carrying both IPv4 and IPv6 rules while retaining legacy IPv4 matching semantics. Legacy wildcard representations are not necessarily equivalent to one CIDR.
- Apply empty snapshots: removing the last rule must clear the receiver's corresponding list.
- Validate and parse the whole snapshot before replacing the live list. Confirm application at every required receiver before enabling IPv6.
- Enumerate actual recipients, not just the gateway named in the migration request. Do not restore intentionally disabled enforcement as a side effect of distributing a new message.

## Check real serialization and identity

- Follow producers, serializers and consumers together. A C++ class containing arrays may emit named text fields rather than its raw layout.
- For sizeof/memcpy packed messages, retain the old layout and select a new layout explicitly. Outer version or record-size fields only help if the consumer actually validates and dispatches on them.
- Trace variable-length protobuf values into consumer-local structures: conversion back into a short fixed array can reintroduce truncation or overflow.
- Verify NUL termination, not character '0', at every copy boundary.
- Check operation mutexes, shard hashes, counters and dedup keys in addition to RPC fields and database columns.

## DDL, reload and cleanup

- Obtain actual DDL before assessing duplicate-key safety. A composite numeric/text key may allow different native IPv6 records with the same zero legacy numeric value.
- Compare cleanup predicates with the full row identity. Numeric-only deletion can erase multiple IPv6 rows even when insertion safely distinguishes them.
- Inspect AND/OR precedence, state, expiration and concurrent re-ban protection in delete SQL.
- Preserve raw database primary-key values for deletion. Compatibility-normalized text can differ from the original stored key, especially when an empty historical field is synthesized as mapped text.
- Where expiration zero means permanent, verify reload includes those records and cleanup never classifies zero as expired.
- Trace insert/upsert, unmute, sequence queries, notifications and restart reload independently; they may use inconsistent key fields.

## Report and verify

Cite exact source paths and line windows. Distinguish local source findings from actual deployed behavior. Mark missing DDL, external consumers, DNS/network setup and client fallback as unverified rather than guessing. In a grilling session, ask independent decisions together, wait for dependent prerequisites, and never treat "continue" as acceptance of unanswered questions.
