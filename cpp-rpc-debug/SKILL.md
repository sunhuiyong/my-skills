---
name: cpp-rpc-debug
description: Debug a C++ service RPC over its JSON HTTP endpoint. Use when the user asks to call, smoke-test, inspect, or debug a C++ RPC interface, gives a fully-qualified RPC method, or needs an RPC request body derived from shared .proto files.
---

# C++ RPC debug

Resolve the contract, resolve the process, then call one endpoint. Keep the run reproducible: record the proto file, group, `sid`, IP, port, URL, request JSON, HTTP status, and response.

## Inputs

Collect:

- RPC method, normally `package.Service.method`.
- Shared proto directory. Default: `/Users/sunhuiyong/Documents/workspace/stt_dy_common/proto`.
- ConfigCenter site (`dev`, `live`, `pre_online`, or `online`) and, when the proto has no unique `groupids`, the service `gid`.
- Request values. Ask for missing business values instead of inventing IDs, enum values, or timestamps.

A full method such as `dy.activesystemtask.ActiveSystemTask.batch_query_user_task_status_custom` is preferred. Resolve a short method only when it is unique.

## 1. Resolve the RPC contract

Run the bundled resolver:

```bash
uv run /Users/sunhuiyong/.agents/skills/cpp-rpc-debug/scripts/cpp_rpc_debug.py \
  schema \
  --proto-dir /Users/sunhuiyong/Documents/workspace/stt_dy_common/proto \
  --method 'package.Service.method'
```

Use its result as the contract source of truth:

- `method` is the HTTP path, including the leading `/`.
- `groupids` supplies the ConfigCenter `gid` when it contains exactly one value.
- `request.message.fields` gives field names, types, cardinality, and `stt_name` aliases.
- `proto_file` identifies the service declaration. Follow request field message types into the same proto directory for nested fields and enum values.

Build JSON with protobuf field names (`user_list`, `task_types`), not `stt_name` aliases (`ul`, `tts`). Use arrays for `repeated` fields. Use numeric enum values when the existing proto or caller convention uses numeric enums. Omit optional fields only when their proto default is valid for the test.

For the example RPC, the request body is shaped like:

```json
{"user_list":[1],"task_types":[1]}
```

This is a shape example only; replace business values with the user's requested values.

Completion criterion: every request field is either present with a value justified by the proto/user request or intentionally omitted because its default is valid; every nested message and enum used by the body has been checked.

## 2. Resolve the first process

Use the `config-center-service-config` skill's authentication convention. For `https://cpp.dz11.com`, `live` and `online` have separate Keychain credentials and absolute 8-hour expiries. Validate the selected site's Keychain Cookie first; only if it is missing, expired, or rejected, try the current clipboard. If the clipboard is empty or rejected, ask the user to copy a fresh Cookie for that site and rerun. Validate a clipboard Cookie before updating Keychain. `CONFIG_CENTER_COOKIE` does not override Keychain for these sites. No Cookie appears in command arguments or output:

```bash
uv run /Users/sunhuiyong/.agents/skills/cpp-rpc-debug/scripts/cpp_rpc_debug.py \
  endpoint \
  --base-url 'https://cpp.dz11.com' \
  --site live \
  --gid 696000
```

The helper calls the read-only ConfigCenter endpoints `login/status` and `server/getserverdeployinfo`, resolves a deployment entry's `mid` through `machine/getmachineinfo` when no IP is present, then sorts process entries by `sid` and returns `first_process`. Machine lookups share the authenticated session and are cached within the command. Use that process's `ip` and **`port`**.

For these C++ JSON RPC calls, the process `port` (the UI column “端口”) can accept HTTP and binary RPC on the same listener. **Do not substitute `httpPort` / “http端口” merely because the command uses curl.** A refused `httpPort` does not prove JSON RPC is unavailable. The observed live AuthServerWriter supports `http://10.108.26.3:25201/dy.auth.Auth.<method>`; its separately listed `35201` was not listening. This is evidence for the port rule, not a reusable deployment address: rediscover the requested environment each time.

The resolver splits proto `groupids` on both `|` and `,`. For multiple groups, use the user's requested process role and verified deployment names to select one; ask only if the role remains ambiguous. Auth's `140000` Reader and `42000` Writer must not be interchanged silently. If endpoint discovery fails, inspect the returned deployment shape before interpreting the error as a missing service; `mid` plus `port` is a valid shape. Do not guess an address or use a stale process from another environment.

If the local machine cannot reach the confirmed endpoint, use an already configured internal SSH host through `ssh-skill` to run the same read-only probe. Do not change the port or inspect/restart production processes before testing the confirmed `ip:port` from that network.

Completion criterion: the selected `site`, `gid`, `sid`, IP, and port are explicit and came from the authenticated ConfigCenter readback.

## 3. Call the RPC

Construct the URL exactly as:

```text
http://<first-process-ip>:<first-process-port>/<fully-qualified-rpc-method>
```

Call the local service using JSON HTTP, matching the service's established interface:

```bash
curl --location 'http://<ip>:<port>/package.Service.method' \
  --header 'Content-Type: application/json' \
  --data '<request-json>'
```

Before running, show the resolved URL and exact request JSON. Use `--data-binary @file` when the JSON is large or contains shell-sensitive characters. Capture the HTTP status and response body; report malformed JSON, HTTP errors, timeout, and connection refusal separately.

Treat RPCs with mutation verbs such as `add`, `open`, `renew`, `delete`, `update`, `set`, `deduct`, `take_on`, or `take_off` as state-changing. Show the exact URL and body and check that the user has authorized that target and change. Existing explicit authorization to test a named account covers the described test and restoration; do not repeatedly ask for the same permission. If scope or values are missing, finish the read-only preparation and ask before writing. Query-like names still require the same contract and endpoint checks; do not infer safety from the name alone when the effect is unclear.

Completion criterion: one call has returned a captured HTTP status and response body, or a concrete transport error has identified the failed stage. Do not blindly retry a state-changing call after a post-connect timeout; first determine whether the request may have reached the service.

### Testing repair RPCs on a named account

Save the account's original values before mutation, with secret-bearing files restricted to the owner. Never copy another affected user's email, password digest, or salt into the test account. Show the test values and restoration plan; test one field group at a time, check HTTP and business status, read back the actual values, restore the original values, and read back again. Stop subsequent tests on a failure; a response of `0` alone is not proof of the stored value. Explicitly report any field left unrestored or any uncertain outcome.

For password restore checks, an authorized write of the test account's own original digest and salt can verify the RPC and persistence without choosing a new plaintext password. Record token invalidation or other side effects, and distinguish digest readback from a successful login test. Final evidence should include the methods, endpoint, status, and restoration result while redacting secrets.

## Output

Report:

1. proto file, fully-qualified method, request/response message;
2. ConfigCenter site, `gid`, selected `sid`, IP, and port;
3. exact URL and request JSON;
4. HTTP status and response body, or the concrete error;
5. whether the call was read-only, state-changing, or uncertain.

Never include the Cookie, authorization headers, or clipboard contents in output or files. Keychain does not automatically delete expired entries; the helper removes them when it next reads them.
