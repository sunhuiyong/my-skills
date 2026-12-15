# 配置中心：读取已部署数据库身份

认证与客户端复用 `/Users/sunhuiyong/.agents/skills/config-center-service-config/SKILL.md`。配置中心 Cookie 按 `live/online` 独立缓存，与 CloudDBA 共用凭据无关。所有操作限于读取接口。

## 首选入口

先由源码确定 JSON 配置文件及连接字段，然后执行：

```bash
uv run --python 3.12 scripts/read_deployed_database.py \
  --site live --server-name OwnerLevelServer \
  --filename log_mysql_config.json --connection-path MysqlConfig0 \
  --host-key Host --port-key Port --schema-key DbName
```

这是已验证示例，不是其他服务的默认字段。脚本声明了固定 Python/HTTP 依赖，`uv run` 自动准备；无需临时编写内联 HTTP 代码。

- `--server-name` 是精确服务组名，可换为 `--gid`；具体进程用重复 `--sid` 限定。只有进程名时先通过目标环境部署列表确认所属组及 SID，不从后缀推算组 ID。
- 不传 SID 时覆盖服务的全部部署进程；每种正整数部署版本仅读取一次，按规范化主机、端口及 schema 合并目标，并保留所有来源进程。
- `--connection-path` 可重复，读取所有由代码确认的相关连接；`--host-key/--port-key/--schema-key` 是该连接下的相对路径。dot 路径支持对象和数组数字索引，不自动猜测键或枚举不相关配置。
- 配置没有库名时省略 `--schema-key`，随后从 SQL/初始化代码确认 schema；主机、端口必须明确。
- 仅处理 JSON 中分开的主机、端口和库名字段；数据库 URL、非 JSON 配置或历史查询仍按相应解析代码/历史客户端读取，不把 URL 直接作为 host 输出。

脚本固定使用 `https://cpp.dz11.com`，按 `site` 自动路由到对应环境。参数先于认证校验；配置含密码的完整内容只在内存解析，stdout 为脱敏 JSON：

```text
site
service: gid/name
config_file
key_paths: connections/host/port/schema
 targets[]: host/port/schema/processes[]
 processes[]: sid/name/version/revision
```

`targets` 是数据库目标，不是配置文件原文；相同实例的多个进程归并。失败退出 `2`，stderr 标识 `config-center` 和失败阶段，不转发完整配置或底层原始响应。

## 与 DDL 结果合并

```bash
uv run --python 3.12 scripts/read_deployed_database.py \
  --site live --server-name OwnerLevelServer \
  --filename log_mysql_config.json --connection-path MysqlConfig0 \
  --host-key Host --port-key Port --schema-key DbName \
| python3 scripts/query_table_ddl.py --site live \
  --deployment - --table owner_experience_admin_log
```

配置中心成功返回 JSON 后，DDL 入口才会认证并查询；空/错误输入、环境不一致或非法部署证据在认证前停止。两步各自校验退出结果；执行 shell 管道时用支持 `pipefail` 的 shell 开启它，避免遗漏上游失败。

线上将两端 `--site` 都设为 `online`，可加已核实的 `--instance-id`；地址仍由部署 JSON 提供，不手工重新填入。输出契约与多目标限制见 [CloudDBA API](clouddba-api.md)。

## 读取顺序与失败条件

| 接口 | 用途 |
|---|---|
| `server/getserverlist` | 按组名或 GID 分页，再精确确认服务身份 |
| `server/getserverdeployinfo` | 分页确认进程 SID、名称及选择范围 |
| `server/getserverconfigfiledeploy` | 读取指定配置在进程上的已部署版本/修订号 |
| `server/getserverconfigfileinfo` | 按每个已部署正整数版本读取内容 |

首两步读完声明总量；提前空页、重复身份、总量变化或超出扫描上限即停止。目标 SID 缺失、版本为零、JSON/键路径缺失也停止，不能回退 `version=0` 最新编辑版本。读取的各版本先解析再合并，不能只读第一个进程的配置代表整个服务。

## 特殊读取与历史查询

历史内容复用 `config_center_history.py --site <目标环境>`，并保留“历史配置 + 当前 DDL”的限定。现有配置中心客户端可导入 `CredentialScope` 与 `open_authenticated_client` 完成其余必要的只读查询；API 字段见配置中心技能的 `references/service-config-api.md`。正常当前 JSON 配置查询使用上述入口，不重复生成客户端脚手架。
