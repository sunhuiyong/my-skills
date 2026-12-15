---
name: querying-live-cpp-service-logs
description: "Read-only C++ service log investigations in 测试环境 / live 站 (*.live.volc-bj-a): resolve service/process machines, query bounded time windows, and correlate UID/RID/session. Use for requests such as 查 live 日志、核对收包/广播/登录流水、定位测试服异常. Start with runtime evidence here; LTS cannot query this environment."
---

# Live C++ 日志取证

入口：**确认进程与机器 → 有覆盖范围的时间窗查询 → 关联业务流水 → 报告证据边界**。
本技能负责服务发现、日志格式和业务字段；`ssh-skill` 负责传输、认证与执行安全。日志取证阶段不要求构造复现测试；确认需要复现或改代码时再转 `diagnose`。

## 1. 确认目标，一次处理认证

从本次加载的技能目录解析脚本路径；下列命令使用当前安装位置。服务组 ID 已知时用 `--gid`，否则用精确服务名：

```sh
uv run --python 3.13 ~/.agents/skills/querying-live-cpp-service-logs/scripts/find_service_hosts.py --service LoginServer
uv run --python 3.13 ~/.agents/skills/querying-live-cpp-service-logs/scripts/find_service_hosts.py --gid 10000
```

返回进程、机器、端口和日志目录。配置中心关键字搜索不可用；直接用该入口。`dev` 别名和华为 LTS 不适用于这批 live 服务。

- 复用配置中心现有认证缓存。出现 `clipboard is empty`、`rejected` 时停止本批服务发现，先让用户将 live 配置中心的有效 Cookie 复制到本机剪贴板；不要让用户在聊天里粘贴，也不要对每个服务重复失败调用。
- 之前已核实的机器映射可复用，但说明来源/核实时间，并确认实际进程目录；没有依据时不猜主机。
- 每个实例通常在 `/home/room/server/<进程>/sync_log`。**先发现实际文件名，不按目录名硬拼日志前缀**：例如 MsgRepeater 编号目录的文件前缀可能不带编号。目录不存在、没有匹配文件与没有命中日志是不同结果。
- 取远程时间和时区后确定查询窗口；不用本机日期猜当天文件。只在需要时使用 `remote_cmd.py` 批量读取时间、进程目录及文件名。SSH 的 Python 预检/平台说明每个任务复用一次。

## 2. 优先使用结构化时间窗查询

```sh
uv run --python 3.13 ~/.agents/skills/querying-live-cpp-service-logs/scripts/query_logs.py \
  --target cpp.a108-26-4.live.volc-bj-a \
  --log-dir /home/room/server/LoginServer1/sync_log \
  --file-glob '11-05*.log' \
  --start '2026-11-05 14:14:00' --end '2026-11-05 14:19:00' \
  --uid 21504 --rid 77618768 \
  --contains 'save open noble history' --contains 'send memberinfores' \
  --decode-nblist --limit 20
```

示例的日期、机器和 ID 都是查询参数，不是日志打印白名单；按本次事件替换。

- 窗口按日志原始时间，首尾均包含；毫秒边界按传入值比较。定位假定文件按追加时间有序，不适用于混排合并日志。
- 只发现指定目录的直接文件；用 `--file-glob` 限定日期/类型，避免遍历无关历史。日期不合法时不参与时间比较或停止判断。
- `--uid` 严格匹配**日志头中的行为者/接收者 UID**，不是正文里任意出现的 UID；`--rid`、`--session` 独立关联。消费者可能以 UID 0 记录消息，此时改用 RID/session 查询，并查看事实中的 STT UID。
- `--contains` 可重复，按消息正文做大小写敏感的 OR 子串筛选；先应用全部条件再计数。省略则不按正文过滤。
- 输出文件实际覆盖范围、窗口内扫描范围、匹配总数、有限条事实及截断标记。`--limit` 默认 20、最大 100，不影响匹配总数。
- 事实保留时间、头部 UID、经校验的进程/源码位置/函数及相关数字字段；不打印正文、昵称、头像、ECI 密文或 JWT。
- `--decode-nblist` 仅对 `memberinfores.nblist` 解一层 STT，报告条目数、`uid/nl/ltc/mf` 和 ECI 是否存在；每条日志最多展示 20 项，并注明条目截断。
- 使用 `--local` 替换 `--target HOST` 可查询本地 fixture，不连接 SSH。

## 3. 特殊只读命令与诊断

非标准日志查询使用同一包装器，不临时拼多层 shell 引号：

```sh
uv run --python 3.13 ~/.agents/skills/querying-live-cpp-service-logs/scripts/remote_cmd.py \
  --target cpp.a108-26-4.live.volc-bj-a --cmd 'date -Is'
```

本地已编写的 Python 取证脚本用 `--python-file <实际存在的脚本路径>`，替代 `--cmd`；入口编码为单行远程命令，不上传或写远程文件。

- 每次仅调用一次 `ssh_skill.py exec prod --menu-target`，没有自动重试。完整编号帧和 SHA-256 校验通过后才接受正文，回显不算结果。
- `--cmd` / `--python-file` 成功时仍输出正文；失败输出安全 JSON，保留错误分类、stage、已知退出码、outcome、请求 ID 和诊断长度。完整的非零退出结果还可附静态错误类别（如语法错误、文件不存在），不回显错误正文。远程非零退出不会被结束标记掩盖。
- 认证/目标选择错误与远程命令失败分开处理。`outcome_unknown` 立即停下，保存请求 ID，按 `ssh-skill` 与用户确认后续验证；不把它改写成“没查到”。
- 缺帧、重复帧、乱序、校验失败或结果截断都不能作为完整查询证据。先报告不完整，避免自动重放同一命令。
- 默认不保存原始传输记录。确有取证需要时才用 `--evidence-file <新文件>`：权限 `0600`、拒绝覆盖；原始记录可能敏感，放在私密目录，不回显或提交。

## 4. 格式与判读

- 实测常见格式是 `时间\x01UID\x01级别\x01进程ID\x01进程名\x01源码位置\x01函数\x01key-log\x01正文`；key-log 常以 `\x02` 分隔，部分实例使用 TAB。不要假设字段之间是空格。
- STT 字段必须按完整键边界匹配：`uid` 不能命中 `giver_uid`，外层不能误取嵌套列表的 UID。原始子串 grep 只用于发现线索，不能单独证明收件人。
- 实际贵族历史字段是 **`memberinfores.nblist`**，不是 `nlist`。字段存在后还要解码确认条目；缺少 ECI 不等于缺少列表。
- TTL、展示时长、屏蔽开关取运行实例配置中的相关白名单键；源码默认值不能当作 live 实际值。
- `missing_log_dir`、`no_files`、`empty_logs`、`invalid_timestamps`、`no_window_data`、`no_matches` 分开报告。`incomplete_parse` / `complete=false` 不是完整零命中；`facts_truncated` 表示仅事实列表有上限。

只在证据需要解释具体业务分支时再定向读源码。已知没有 CodeGraph 索引的 worktree 不重复探测；遵守仓库图查询规则，必要的 GitNexus 刷新保留原分析模式，不顺手降级 PDG。

## 5. 完成标准

报告事件时间、UID/RID/session、主机/进程/文件、覆盖范围和可核验的脱敏字段；明确区分“组包/提交到 Gate”“Gate 收到”“客户端收到/展示”。仅有发送调用日志不能证明端上收到。

若覆盖不足、解析不完整或认证失败，说明缺口，不作未发生/未发送结论。不改配置、不重启服务、不重放收费业务请求。

本地回归入口：

```sh
uv run --python 3.13 python -B -m unittest discover \
  -s ~/.agents/skills/querying-live-cpp-service-logs/scripts/tests -v
```
