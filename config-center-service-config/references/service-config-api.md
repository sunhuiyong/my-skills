# 服务配置 API 参考

前端路由为 `/{site}/api/server/<endpoint>`，不带 `.php` 后缀：

```http
POST <gateway-origin>/<site>/api/<endpoint>
Content-Type: application/json
Cookie: deploy_sesssion_id=<value>
```

`gateway-origin` 是域名，例如 `https://cpp.dz11.com`；`site` 为 `live`、`pre_online`、`online` 或 `dev`。成功响应的顶层字段为 `error: 0` 和 `msg: "success"`；HTTP 成功不等于业务成功。

## 只读接口

| 接口 | 请求 | 用途 |
|---|---|---|
| `login/status` | `{}` | 验证 Cookie。 |
| `server/getserverbaseinfo` | `{"gid": gid}` | 读取服务基础信息；部分已部署版本会返回内容更新所需的 `etcdInfoId`。 |
| `server/getserverconfigfilelist` | `{"gid": gid, "curpage": 1, "pgsize": 1000}` | 枚举文件名、`rpath`、MD5、版本和修订号。 |
| `server/getserverconfigfileinfo` | `{"gid": gid, "filename": filename, "version": 0}` | 读取当前内容及真实版本、修订号。 |
| `server/getserverconfigfiledeploy` | `{"gid": gid, "filename": filename}` | 查询各 `sid` 当前部署版本。 |
| `server/getserverdeployinfo` | `{"gid": gid, "curpage": 1, "pgsize": 1000}` | 枚举可下发的 `sid`。 |
| `machine/getmachineinfo` | `{"id": machine_domain}` | 按机器域名读取配置中心登记的 IP。 |

### 按机器域名查询 IP

部署信息中的 `mid` 对应机器接口的 `id`。例如 live 请求路径为 `/live/api/machine/getmachineinfo`，online 自动替换为 `/online/api/machine/getmachineinfo`。响应 `data.ip` 是 `{"type": number, "ip": string}` 数组；保留类型项，同时对相同 IP 去重。类型含义由配置中心维护，不在客户端推断。

### 按时间点查询历史内容

`getserverconfigfileinfo` 的 `version: 0` 表示当前最新版本；传入正整数可读取对应历史版本。响应包含该版本的 `content`、`contenthash`、`version`、`revision`、`lastUpdateTime` 和 `lastUpdatePerson`。

服务端没有按时间过滤或列举全部历史版本的接口。CLI `config_center_history.py` 先读取当前版本，再基于版本号有序、修改时间单调递增这一配置存储约束做二分查找，返回 `lastUpdateTime < --before` 的最大版本。时间格式来自 PHP 的 `Config::LAST_UPDATE_TIME_STYLE`：`Y-m-d H:i:s`。

## 写接口

### 更新内容

`server/modserverconfigcontent` 的基础字段为：

```json
{
  "gid": 100000,
  "filename": "example.json",
  "content": "URL_ENCODED_FILE_CONTENT",
  "contenthash": "MD5_OF_DECODED_BYTES",
  "etcdInfoId": 1
}
```

该接口只更新内容，不下发。PHP 响应里的版本和修订号固定为 `0`，必须调用 `getserverconfigfileinfo` 回读。仓库当前前端和 PHP 版本只使用前四个字段，但线上仍存在要求 `etcdInfoId` 的兼容版本；CLI 在实际更新前通过 `getserverbaseinfo` 读取该值，存在时随请求发送，不存在时省略。

### 下发指定版本

`server/modserverconfigdeploy`：

```json
{
  "gid": 100000,
  "filename": "example.json",
  "version": 6,
  "deploy": [100001, 100002]
}
```

PHP 会按最多 50 个 `sid` 分批调用后端。接口响应里的版本和修订号同样不能用于验证；必须回读每个目标 `sid`。

### 新增并下发

`server/addserverconfigfile`：

```json
{
  "gid": 100000,
  "filename": "example.json",
  "rpath": "conf",
  "fileDesc": "example service configuration",
  "content": "URL_ENCODED_FILE_CONTENT",
  "contenthash": "MD5_OF_DECODED_BYTES",
  "deploy": [100001, 100002]
}
```

该接口自身加锁并解锁，所以不能再套服务组外层锁。

## 锁和调用顺序

已有配置的 CLI 顺序为：

```text
同一持久 HTTP 会话内连续 3 次已认证连通性检查
  ↓
getserverbaseinfo（仅内容更新，读取兼容字段 etcdInfoId）
  ↓
premodify
  ├─ 后台：每 5 秒 modifing（单次 3 秒，最多快速尝试 3 次）
  └─ 主流程：modserverconfigcontent（需要更新时）
             → getserverconfigfileinfo
             → 检查后台是否明确丢锁
             → modserverconfigdeploy（需要下发时）
             → 轮询 getserverconfigfiledeploy
endmodify
```

浏览器会异步发送 `modifing`，失败只记录日志；它不会等待心跳响应后再保存。CLI 同样把第一次心跳安排在新锁取得 5 秒后，但心跳的 3 秒超时显著短于后端 30 秒租约。CLI 使用持久 HTTP 连接池，使门禁、加锁、更新、下发和回读尽量复用已建立的 TCP/TLS 连接；入口断开时再自动重连。短暂网络失败不等于丢锁；后端返回 `Server not found` 或 `Editing without lock` 时，CLI 会把丢锁信号传回主流程并阻止下一次写操作。`premodify` 的明确失败仍是致命错误，`endmodify` 始终在 `finally` 中尝试。

## 超时语义

- 默认 TCP/TLS 建连上限为 5 秒，读取超时由 `--timeout` 控制；门禁与心跳使用 3 秒的短超时策略。
- HTTP 连接池保留已建立连接 30 秒并启用 HTTP/2；当前 nginx 只提供 HTTP/1.1 时仍可复用 keep-alive 连接。
- `login/status`、`server/get*` 和 `machine/get*` 是只读接口，网络失败最多重试 3 次。
- 只有 `ConnectError` 或 `ConnectTimeout` 能证明请求未送达，此时写接口可安全重试；连接建立后的其他请求错误不得自动重试。
- 连接建立后的写失败不重试，因为请求可能已在服务端完成。
- 内容更新响应丢失：轮询配置信息；版本或修订号变化即确认更新已发生。
- 下发响应丢失：轮询所有目标 `sid`；版本和修订号全部匹配才确认成功。
- 无法确认时退出并提示重跑。同一命令会重新生成计划：已更新但未下发会成为 `deploy`，全部完成会成为 `noop`。

## 内容约束

- 内容先 URL encode；MD5 对编码前字节计算。
- 内容最大 1,024,000 字节。
- `.json` 先按前端 `JSON.stringify(value, null, 4)` 的效果格式化。
- 更新 JSON 时，PHP 会尝试从旧内容恢复被遮蔽的密码字段，远端 MD5 因而可能不同于本地 MD5。
- 普通服务 `gid` 通常为 1000 的整数倍；`sid` 通常位于 `gid + 1` 至 `gid + 999`。

## 源码依据

- 前端更新与心跳：`ConfigCenter/web/config_center/front_src/src/containers/ServerDetail/ServerConfig.jsx`
- 前端请求封装：`ConfigCenter/web/config_center/front_src/src/util/Remote.js`
- PHP 内容更新：`ConfigCenter/php/server/modserverconfigcontent.php`
- PHP 下发：`ConfigCenter/php/server/modserverconfigdeploy.php`
- PHP 锁：`ConfigCenter/php/server/premodify.php`、`modifing.php`、`endmodify.php`
