# CloudDBA API 与命令

固定 origin：`https://clouddba.dz11.com`。自动入口为 `scripts/query_table_ddl.py`；底层单页/DDL 入口为 `clouddba_session.py --site live|online ...`，均复用 `clouddba.sh` 发出 GET，同时检查 HTTP 成功和业务 `code == 0`。以下命令从技能目录执行。

## 自动分页、匹配和 DDL（首选）

优先通过 [配置中心读取入口](config-center-readonly.md) 取得部署 JSON，再交给本工具，减少手工重填地址和漏报版本：

```bash
python3 scripts/query_table_ddl.py --site live \
  --deployment - --table owner_experience_admin_log
```

`--deployment -` 从 stdin 接收，亦可指定文件。要求 JSON 的 `site` 与 CLI 一致，所有目标有合法主机、端口、来源进程及正整数部署版本，schema 可未知。输出仅保留明确的证据字段，不复制输入中的任意附加字段。来源进程与 DDL 匹配结果合并输出：

```text
site / complete
 deployment: site/service/config_file/key_paths/targets
 results[]: site/configured_host/database/coverage/ddl/processes
```

校验全部输入之后才认证；多目标共用一次 CloudDBA 会话。失败在 stderr 输出 `complete:false`、已完成 `results`、部署依据、当前覆盖信息和 `pending_targets`（含失败及尚未处理目标），退出 `2`。`--instance-id` 只允许所有目标属于同一主机/端口且已知 schema 的 online 输入；它仍不会绕过地址核对。未知 schema 可用源码已确认的 `--schema` 补足，已知 schema 不允许用 CLI 改写。代理映射仍由调用方举证，不自动猜测。

**兼容独立地址模式：** 在代码与已部署配置已单独确认之后调用，不负责猜测配置键或服务身份：

```bash
python3 scripts/query_table_ddl.py --site live \
  --host livestr04.master.mysql.live.dba.unp.oyw --port 3323 \
  --schema stt_owner_level_log --table owner_experience_admin_log

python3 scripts/query_table_ddl.py --site online \
  --host rm-2zel1320o8talql3o.mysql.rds.aliyuncs.com --port 3306 \
  --schema stt_owner_level_log --table owner_experience_admin_log --instance-id 342
```

示例地址与 ID 都只适用于该已核实实例。参数先校验，再解析一次共享会话；各页及 DDL 请求通过环境复用凭据，不重复读钥匙串或验证会话。参数详见 `--help`。

- `--schema` 仅在代码与配置未给 schema 时省略；跨库同名表产生多条匹配即停止。
- `--instance-id` 仅用于线上且要求 `--schema`；省略时线上扫描全量候选。主机、端口、库名与表名仍联合校验。
- 默认每页 1000、最多 100 页，必要时显式调整 `--page-size/--max-pages`。达到上限仍未覆盖总数即失败，即使已有一个候选也不查询 DDL。
- 提前空页、重复页、跨页重叠、总数变化、计数矛盾及结构错误均停止。完整扫描后，按数据库身份去重；零/多条匹配停止，同身份不同表记录 ID 也视为歧义。
- 独立地址模式成功 stdout 为 JSON：`site/configured_host/database/coverage/ddl`；失败 stderr 为错误及已知覆盖信息，部署合并模式另含上面的来源字段。候选样本最多 20 条，不是全量候选承诺。脚本不会自动解析或猜测代理别名，映射证据由调用方提供。

下面保留底层接口和单步排障命令。

## 线上：表记录 → DDL（已端到端验证）

### 表列表

`GET /v1/instance/getTableInfo`，筛选参数为 `page/limit/db/name/instance_id`：

```bash
python3 scripts/clouddba_session.py --site online \
  tables owner_experience_admin_log 1 10 \
  --db stt_owner_level_log --instance-id 342
```

此为已验证示例，不是默认库或实例。`TABLE_NAME` 映射为 `name`，`--db` 映射为 `db`。线上传测试用的 `table_name` 曾返回业务错误 `31000`。

返回 `{items,total}`，原始行包含 `Name/db/db_host/db_port/instance_id/id`。按照 SKILL.md 的实例匹配规则核对，不依赖标题或同名表判断环境。

**实例 ID 未知：** 先复用任务已有的、带来源且可核对地址的实例记录或请求。当前脚本没有按主机查询实例 ID 的接口；可用无选择器命令分页发现：

```bash
python3 scripts/clouddba_session.py --site online tables TABLE_NAME 1 1000
```

此时仅发送 `page/limit`，`TABLE_NAME` 不发送服务端筛选，脚本会告警。按已确认主机、端口、schema、表名精确匹配，保留来源。结果过大而未完成扫描时报告覆盖缺口，可请求对应实例的表列表筛选 cURL 取得参数依据；不能把首屏未命中解释为无表。取得实例 ID 后重新执行带选择器查询。

### DDL

`GET /v1/instance/getTableDdl?id=<表记录id>`：

```bash
python3 scripts/clouddba_session.py --site online ddl < selected-row.json
```

脚本要求原始行含 `id/instance_id/db_host/db_port/db/Name`，请求只发送表记录 `id`，核对 `.data` SQL 中的表名。

| 标识 | 用途 |
|---|---|
| 服务 `gid/sid` | 配置中心服务组/进程身份 |
| `instance_id` | 线上表列表的数据库实例筛选 |
| 表记录 `id` | 线上 DDL 查询 |

三者不互相推算。已验证示例的 `instance_id=342`、表记录 `id=402354842`；实际查询始终取本次匹配行。

## 测试：全量表候选 → 配置匹配 → DDL（已端到端验证）

### 表列表

`GET /v1/instance/DBTestTable`：

```bash
python3 scripts/clouddba_session.py --site live tables TABLE_NAME 1 1000
```

请求契约来自用户提供的表列表 cURL：`page/limit/ip_dns=/db_type=mysql/table_name/table_schema=`。脚本保持 `ip_dns` 和 `table_schema` 为空，先收集该表名的所有候选，不增加未经验证的 `prop/order` 参数，不要求用户先选实例或提供实例 ID。

读完分页后按配置中的主机（域名、IP 或有证据的代理后端映射）、端口和已知 schema 联合匹配，表名仍按 `table_name` 精确过滤。配置未给 schema 时沿 SQL 限定名、`USE` 或初始化代码追踪，无法唯一定位则报告候选，不能只凭同名表选第一条。`dbaTestDBlist` 不是这条查询链的必要步骤。

`items:null,total:0` 转为 `items:[]`。空结果先核对请求是否包含空 `table_schema` 且符合上述契约，再检查会话、权限及采集覆盖；零条本身不说明实例参数未知或要求先选数据库。

### DDL

`GET /v1/instance/DBTestTableDDL2`：

```bash
python3 scripts/clouddba_session.py --site live ddl < selected-row.json
```

请求从同一原始行提取 `create_time/data_length/db_host/db_port/db_title/dns/index_length/table_comment/table_name/table_rows/table_schema/table_type/update_time` 并 URL encode。脚本同时核对 `.data.items.Table` 与 SQL 内的建表名称，输出 `.tbDDL` 或 `["Create Table"]`；缺少 SQL 或任一表名不一致即失败。

真实验证案例：`owner_experience_admin_log` 返回 3/3 条候选，分别含 `pre/live/dev` 数据库；匹配 `live` 已部署配置后唯一命中 `livestr04.master.mysql.live.dba.unp.oyw:3323`（行中 `db_host=10.108.33.200`）、`stt_owner_level_log`，再用该完整行取得 DDL。用户提供示例的 `pre` 域名/3327 记录不能替代这个 `live` 实例；示例地址不作为其他查询的默认值。

## 分页与返回语义

- 页大小最大 1000，从第一页递增，累计读取覆盖声明 `total` 后完成；去重保留原始行。
- 服务端筛选仍需精确后过滤。提前空页、总数变化或结构异常均记录不完整范围。
- 表元数据的行数、更新时间、采集时间均不等于 DDL。DDL 接口返回当前结构，即使配置按历史版本读取，也不代表历史 DDL。
- `selected-row.json` 只含已匹配原始表元数据，无认证值或数据库密码；优先通过内存管道传递。

## 会话与请求依据

凭据来源：`CLOUDDBA_X_TOKEN` + `CLOUDDBA_AUTHORIZATION` 环境变量 → macOS Keychain 24 小时缓存 → 剪切板浏览器 cURL。缓存及剪切板候选通过目标 `site` 的列表入口验证。两环境复用 CloudDBA 会话，配置中心 Cookie 则按环境独立。

从 cURL 提取 `x-token` 请求头（头名不区分大小写）和 Cookie 中的 `Authorization`（名称精确匹配），两个字段均发送。恢复展示转义后仅解析文本，重构固定 origin 请求。凭据经环境和 curl 标准输入配置传递，原始 cURL 不保存、不执行、不跟随携带认证的重定向。

用户提供请求时，先报告脱敏的路径、参数及字段 presence，按上述接口判断请求属于哪一阶段；表列表请求只能提供记录，不能作为 DDL 查询成功的证据。接口已验证时复用脚本，不重复请求用户复制。

CloudDBA 的 `live/online` 凭据相同，统一使用 Keychain service `codex.clouddba.session.v1`、account `meta/chunk.N`，键名不加环境后缀。一处更新两环境共用，切换环境只改变请求入口，不新建缓存或要求重新复制凭据；仅缓存缺失、过期或明确认证被拒绝时刷新。验证接口只将 HTTP 401 或已确认的整数业务码 `3` 视为认证失败；HTTP 403、重定向、未知业务码、网络及格式异常保留有效缓存并报错。参数用法错误在读取钥匙串/剪贴板之前返回。这里复用的是 CloudDBA 会话，配置中心仍按环境独立缓存。会话 JSON 经 base64 后按 100 字符分片存储并回读验证，复用配置中心的 `config_center_keychain.py`。非交互环境锁定时停止并提示在可见终端解锁，密码仅由 Apple `security` 读取。

## 验证

脚本或接口契约改动后执行：

```bash
python3 -B -m unittest discover -s scripts -p 'test_*.py' -v
bash -n scripts/clouddba.sh
```

真实验证应分别记录环境、表身份、列表计数、DDL 结果；认证缺失时报告未验证，不把离线测试当作端到端成功。
