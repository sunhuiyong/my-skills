---
name: config-center-service-config
description: 仅通过 CLI 查询服务配置历史内容、按机器域名解析配置中心登记的实际 IP，或对比、更新、新增配置并按进程下发和回读验证；用户要查机器 IP、按时间找版本、核对或发布服务配置时使用。
---

# 配置中心服务配置

使用 `scripts/config_center_history.py` 查询历史内容，使用 `scripts/config_center_machine_ip.py` 将机器域名解析为配置中心登记的实际 IP，使用 `scripts/config_center_service_config.py` 管理服务组 `gid` 下发到进程 `sid` 的配置。所有流程都不依赖浏览器；通过 `uv run` 自动准备固定版本的 Python 和 HTTP 依赖。

## 输入

取得配置中心域名和环境（默认 `live`）。配置发布还需要 `gid` 与本地文件或目录；机器 IP 查询需要机器域名。对 `https://cpp.dz11.com` 的 `live` 和 `online`，三个脚本共用 Keychain 中按环境分开的 `deploy_sesssion_id`：Generic Password 的 service 为 `codex.config-center.deploy_sesssion_id.v1`，account 分别为 `live` 和 `online`，密码数据为含 `cookie` 和绝对 Unix 秒时间戳 `expires_at` 的 JSON，各自从写入时起有效 8 小时。优先读取并通过对应环境的 `login/status` 验证 Keychain Cookie；仅在缺失、本地到期或服务端拒绝时删除旧条目，尝试当前剪切板，验证成功后更新 Keychain。写入时通过私有伪终端回答 `security` 的两次密码数据提示，Cookie 不进入进程参数、日志或回复；写入后回读并比较完整缓存，只有一致才算成功。若登录 Keychain 被锁且命令运行在用户可见的前台 TTY，脚本直接运行 Apple 的 `security unlock-keychain`，由该进程读取不回显的 macOS 登录密码，然后只重试一次。非交互执行不会读取密码，而是停止并给出本地解锁命令；在可见终端完成解锁后重新运行原命令。其他 Keychain 读取、删除或缓存故障仅告警，本次命令仍可使用已经验证的内存 Cookie。剪切板为空或验证失败时提示用户复制对应环境的新 Cookie 并重试。若后续请求才报凭据失效，也会尝试更新缓存，但不会自动重放原请求；检查结果后重新运行命令。首次使用前把对应环境的 Cookie 复制到剪切板；脚本接受裸值、`deploy_sesssion_id=...` 或单行 Cookie。`live`/`online` 不读取 `CONFIG_CENTER_COOKIE` 环境变量，避免它覆盖 Keychain；`dev`、`pre_online` 或其他网关仍可使用该环境变量，但不写 Keychain。不得把凭据写进技能文件或回复。

## 工作流

1. **生成计划。** 首先运行不带 `--apply` 的只读命令，确认环境、`gid`、动作、文件和目标 `sid`。
   - 远端无同名文件：`add`。必须确定 `rpath`；仅当现有配置只有一个路径时才自动继承。
   - 同名文件 MD5 不同：`update`。
   - MD5 相同但目标进程版本落后：`deploy`。
   - 内容和目标进程均一致：`noop`。
2. **取得确认。** 只有用户明确要求新增、修改或发布时才运行 `--apply`。查看、核对、比较止于计划。
3. **通过发布门禁。** 写入前在同一持久 HTTP 会话中连续完成 3 次已认证连通性检查；任一次失败都在加锁和写入前停止。
4. **更新并下发。** 对已有配置，脚本自动执行 `premodify`，后台每 5 秒续租；心跳以 3 秒超时在锁 TTL 内快速重试。服务端明确报告锁不存在时停止后续写入。新增接口自身加锁，不套外层锁。
5. **回读验证。** 内容更新后读取真实版本和修订号，下发后轮询每个目标 `sid`。仅在 HTTP 客户端明确报告建连失败时才安全重试写请求；可能已送达的写请求先用版本或逐进程状态对账，无法确认时停止并提示原命令可安全重跑。
6. **报告。** 成功时报告动作、文件名、远端 MD5、版本、修订号和 `sid`。省略 Cookie、请求头、完整配置内容及密码字段。

## 执行命令

以下命令在本技能目录执行。无需把 Cookie 放进命令行或导出到 shell；缓存缺失、过期或被拒绝时，先在本机复制相应环境的 Cookie，再运行命令。

若非交互执行报告登录 Keychain 已锁定，在用户可见的本地终端运行下面的命令并直接向 Apple `security` 输入登录密码；不要增加 `-p`，也不要把密码发给 Codex。解锁成功后重新运行原配置命令：

```bash
/usr/bin/security unlock-keychain \
  /Users/sunhuiyong/Library/Keychains/login.keychain-db
```

按机器域名查询配置中心登记的实际 IP：

```bash
uv run scripts/config_center_machine_ip.py \
  --base-url 'https://cpp.dz11.com' --site live \
  --machine-domain 'cpp.a108-26-4.live.volc-bj-a'
```

脚本调用当前站点的 `machine/getmachineinfo`，因此 `--site online` 会自动改用 `/online/api/machine/getmachineinfo`。输出包含首个 IP、去重后的 IP 列表、带服务端类型的原始 IP 项和机器状态；不要自行用 DNS 结果代替配置中心登记值。

查询某个时间点之前最近一个版本的完整内容：

```bash
uv run scripts/config_center_history.py \
  --base-url 'https://cpp.dz11.com' --site live --gid 56000 \
  --filename config.json --before '2026-09-10 12:00:00'
```

`--before` 使用配置中心服务端本地时间 `YYYY-MM-DD HH:MM:SS`，边界严格排除：更新时间恰好等于该时间的版本不会返回。结果包含内容、MD5、版本、修订号、更新时间和修改人。该查询只读，通过版本号二分查找，找不到更早版本时明确失败。

单文件只读计划：

```bash
uv run scripts/config_center_service_config.py \
  --base-url 'https://cpp.dz11.com' --site live --gid 56000 \
  --file /path/to/config.json
```

确认计划后更新并下发：

```bash
uv run scripts/config_center_service_config.py \
  --base-url 'https://cpp.dz11.com' --site live --gid 56000 \
  --file /path/to/config.json --apply
```

覆盖默认目标进程时加 `--processes 56001,56002`。新增配置无法唯一继承目录时加 `--relative-path conf`。

目录批量比较始终只读：

```bash
uv run scripts/config_center_service_config.py \
  --base-url 'https://cpp.dz11.com' --site live --gid 56000 \
  --compare-dir /path/to/script --glob '*.lua'
```

## 安全边界

- 机器 IP 查询和 `--compare-dir` 永远只读；`machine/get*` 与其他读取接口一样可安全重试。
- 历史内容仅在用户明确要求时输出；不要在回复中重复可能包含密码的完整内容。
- 读取异常、加锁失败或业务错误时停止；Cookie 被拒绝时只尝试一次剪切板候选，候选未通过对应环境验证就停止，绝不写入 Keychain；只有配置列表明确没有同名文件才判定为新增。
- 短暂的心跳网络失败只告警；`Server not found` 或 `Editing without lock` 表示 30 秒租约已经丢失，必须停止后续写入或下发。
- 整个命令复用同一 HTTP 连接池；入口断开时自动重连，不为每个 API 调用重新建立 TCP/TLS 连接。
- 写请求只有在客户端明确报告 TCP/TLS 建连失败时才重试；连接建立后的超时一律视为结果未知并先回读。
- Keychain 没有自动 TTL；脚本读取时检查 `expires_at` 并删除过期条目，服务端可能更早使 Cookie 失效。缓存跨 Codex 会话存在，不能当作“对话结束自动清除”。Cookie 可能暂留于用户剪切板或显式环境变量；脚本只把验证后的值放入本机 Keychain 密码数据、当前 Python 进程内存和 HTTP 请求头，不放入命令行参数、日志、技能文件或回复。登录密码只能由用户直接输入 Apple `security unlock-keychain` 的不回显终端提示；绝不能使用 `-p`、让 Python 读取密码、把密码发给 Codex，或写入环境变量。不要用 `security find-generic-password -w` 在工具输出中显示缓存内容。
- `.json` 可能由服务端恢复受保护字段，最终结果以远端回读的 MD5、版本和修订号为准。
- API 字段、编码、锁、超时恢复和源码依据见 [服务配置 API 参考](references/service-config-api.md)。
