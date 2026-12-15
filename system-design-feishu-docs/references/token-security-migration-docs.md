# Token 安全迁移类方案文档收口

适用于“升级 Token 随机性，同时为无法升级的历史客户端补签名防护”的项目方案。正文优先保持三个一级章节：**项目背景、技术方案、上线方案（含灰度）**。用户要求先审大纲时，只给大纲；收到明确确认后再创建飞书文档。不要自动扩成目标、非目标、接口、监控、测试等一串一级章节，必要内容并入上述三章。

## 先拆清两项独立改造

1. **基础 Token 生成升级**：覆盖所有长 Token、短 Token及所有重新签发入口，统一使用 CSPRNG；与客户端是否历史版本无关。
2. **历史客户端增强 Token**：仅为无法携带外层 JWT 的客户端增加类似 JWT 的复杂格式或签名尾缀。它只是前置纯 CPU 防护；验签通过后，原有长 Token 状态校验、短 Token Redis 对比、过期、删除、封禁、强制更新等检查一个都不能少。

不要把第二项写成替代 Redis 校验的无状态 Token，也不要把两项改造的长度、灰度和回滚过程混为一谈。

## 前置调研必须形成结论

- 历史客户端识别方式只在 `ct`、`biztype`、`ct + biztype` 三者中选定一种正式规则；它们是候选方案，不是默认同时支持的三套规则。
- Token 长度调研覆盖客户端接收/本地存储/发送、网关、业务服务、RPC 参数校验、Token 服务、Redis 固定数组、日志和 MQ；同时检查字符集、分隔符、正则和静默截断。
- 若 uid 会跨多个客户端使用，uid 灰度条件必须与“该客户端已支持新格式”组合，不能因某个 uid 在新客户端命中灰度，就让它在不兼容的历史客户端也收到新长度 Token。

## 安全随机源与 Token 长度必须分别论证

不要把“换成 `RAND_bytes`”直接等同于“Token 足够安全”。需要同时回答：

1. 随机源是否不可预测；
2. 输出随机空间是否达到安全目标。

当前 16 个小写十六进制字符只承载 8 个字节，即 64-bit 随机空间。若原实现以 `rand()`、时间、uid 等可预测因子拼接后再做 MD5 截断，实际安全性可能更差；MD5 不会凭空增加输入熵。`RAND_bytes(8)` 能消除可预测性，但输出仍只有 64 bit，**不得作为长生命周期 bearer Token 的最终推荐方案**。

本类方案默认以至少 128-bit 随机空间为安全基线：

| 生成与编码 | 字符长度 | 随机空间 | 定位 |
|---|---:|---:|---|
| `RAND_bytes(8)` + hex | 16 | 64 bit | 仅应急过渡，不作为最终方案 |
| `RAND_bytes(12)` + Base64URL | 16 | 96 bit | 长度不变但字符集变化，仍低于默认基线 |
| `RAND_bytes(16)` + Base64URL（无 padding） | 22 | 128 bit | 紧凑方案，需验证新字符集 |
| `RAND_bytes(16)` + lowercase hex | 32 | 128 bit | **原系统已使用 hex 时优先推荐**：只改变长度，不改变字符集 |

因此，已有系统若原 Token 是 16 字符小写 hex，正式推荐通常写成：

```text
RAND_bytes(16 bytes)
→ lowercase hexadecimal encoding
→ 32-character Token
```

必须检查 `RAND_bytes` 返回值；失败时拒绝签发并告警，不能回退到 `rand()` 或其他弱随机方案。

## Redis 二进制定长结构的迁移陷阱

如果 Redis value 直接序列化 packed C/C++ 结构，例如：

```cpp
uint8_t version;
char token[16];
int expire_time;
```

不能只把 `char[16]` 改成 `char[32]`。旧 value 的二进制长度较短，而读取代码若按新结构执行 `size < sizeof(new_struct)` 检查，所有存量数据都会解析失败；即使勉强 memcpy，后续字段偏移也会变化。

正确做法：

1. 保留 v1 结构定义，并新增 v2（32 字符 Token）结构；
2. 读取端根据 value 长度和已有 `version` 字段区分 v1/v2；
3. 先全量部署双读能力，写入仍保持 v1；
4. 灰度开启后新写 v2，旧数据继续读 v1；
5. 等旧 Token 自然过期后，再评估移除 v1 读取。

## 两条灰度路径分别设计

### 基础 Token 升级（长度由 16 变 32）

采用“先读后写”：

1. 客户端、网关、RPC、业务服务、dy_token、Redis、日志和监控同时支持 16/32 字符；
2. 全量上线 v1/v2 双读，保持 v2 签发关闭；
3. 对内部和指定生产 uid 开启精确白名单，且叠加客户端兼容条件；
4. 稳定后在兼容客户端范围内按固定 `uid % N` 分桶逐步提高阈值；
5. 全链路确认后覆盖全部分桶，停止旧算法写入；
6. 旧 Token 不强制失效，随登录、续期、交换、强制更新和自然过期淘汰。

回滚时只关闭 v2 新签发，不能回滚 v2 读取；已签发的新 Token 继续有效。灰度期间观察随机源失败、格式/长度异常、Redis 新旧解析、鉴权成功率和跨客户端兼容问题。

### 历史客户端增强 Token

先全量上线解析/验签能力，再逐步签发：内部精确 uid 白名单 → 少量真实 uid 白名单 → 在已命中历史客户端识别条件的人群内按稳定 `uid % N` 分桶调阈值 → 目标范围全量。精确白名单优先于取模；未命中历史客户端识别条件的用户，即使落入取模范围也不签发增强 Token。白名单和取模只控制新签发，已签发增强 Token仍需持续验签，直到自然过期或被原有失效机制注销。

## 主方案与实施细节分层

用户要求项目文档精炼时，不要在主方案继续堆实现表格。主方案只保留三章：

1. **项目背景**：一句话说明当前鉴权链路，然后直接指出两个核心问题；
2. **技术方案**：每个阶段各用一段写清最终决策；
3. **上线方案**：写两大阶段及各自“兼容读取 → 精确 uid 白名单 → uid 取模 → 全量 → 存量收敛”的主流程。

把算法对比、Redis v1/v2/v3、签名字段、二进制布局、验签顺序、密钥轮换、监控测试和回滚细节迁到独立实施文档。主文档和实施文档用飞书文档引用互相链接。背景中的当前链路应直接表述为：客户端携带 JWT，网关完成解码、验签、有效期和字段合法性校验后转给业务服务，业务服务提取原始 Token 并调用 Token 服务对比；历史客户端仍走旧接口。核心问题收敛为“旧 Token 算法不安全且只有 64-bit 熵”和“无法升级的历史客户端缺少 JWT 类防护并遗留接口风险”。长度限制是实施约束，不列为第三个背景问题。

## 历史客户端增强短 Token 的收口格式

第二阶段细节必须逐项与用户确认，未确认前只标为候选。若采用本参考方案，Redis 不保存完整增强 Token，也不增加 `protection_mode`；短 Token 记录继续保存 `_version + raw_short_token + expire_time`：

- v1：旧 16 字符 raw Token；
- v2：第一阶段 32 字符 raw Token；
- v3：32 字符 raw Token，使用时必须携带并通过增强签名。

灰度配置只决定新签发是否写 v3，不能替代持久记录版本。否则扩大或缩小灰度时会误伤存量 Token。v3 请求若只携带剥离尾缀后的 raw Token，必须拒绝，不能退回普通 Token 对比。

### 固定 64 字符格式

```text
<raw_short_token:32>.<metadata:8>.<signature:22>
```

metadata 使用固定 6 字节二进制，随后做无 padding Base64URL：

```text
uint8  format_version
uint8  kid
uint32 expire_time  // Unix 秒，大端序
```

6 字节固定编码为 8 个 Base64URL 字符。编码时逐字段写入，禁止直接 `memcpy` C/C++ struct；解析时要求 8 字符、无 `=`、解码后恰好 6 字节，并拒绝未知格式版本、无效 kid 与非规范编码。`format_version` 是传输协议版本，不等于 Redis `_version`。

签名固定覆盖：`format_version`、`kid`、`expire_time`、`raw_short_token`、`uid`、`long_token_id`、`client_type`、`biz_type`。前三项通过可见的 metadata 段整体参与签名，后四项直接取自现有鉴权 RPC，不重复写进 Token。最终规范签名原文是可见 ASCII，而不是混合二进制：

```text
metadata_binary =
    uint8(format_version)
    || uint8(kid)
    || uint32_be(expire_time)

metadata = Base64URL_NoPadding(metadata_binary)

sign_text =
    "dy_token_short"
    + "|" + raw_short_token
    + "|" + metadata
    + "|" + decimal(uid)
    + "|" + decimal(long_token_id)
    + "|" + decimal(client_type)
    + "|" + decimal(biz_type)

hmac = HMAC-MD5(key[kid], ASCII(sign_text))
signature = Base64URL_NoPadding(hmac)
```

签名原文规范必须写死：分隔符固定为 `|`；raw Token 固定为 32 个小写 hex 字符；metadata 固定为 8 个无 padding Base64URL 字符；整数使用无符号十进制，禁止前导零、正号、空格和本地化格式；签名输入不包含结尾 NUL。签发与验签必须复用同一个 `BuildV3SignText`，避免两条链路各自拼接产生漂移。metadata 仍需解码以读取 `format_version/kid/expire_time`，但 HMAC 直接签可见的 8 字符 metadata。

HMAC-MD5 直接输出完整 16 字节，不截断；无 padding Base64URL 后为 22 字符。验签比较解码后的 16 字节并使用常量时间函数。`format_version` 在服务端固定映射算法，Token 不携带可由请求方选择的 `alg`；未知版本直接拒绝。用户最终确认 HMAC-MD5 后，应锁定为当前项目决策，不再重复劝改算法，只保留版本化升级路径。`appid`、`req_src`、`client_ip`、`dev_id`、`room_id` 等调用方、追踪或动态字段默认不签名。

### 有效期一致性

签发 v3 时，metadata 与 Redis 中的 `expire_time` 必须来自同一个值；验签通过并读取 Redis 后要求二者完全相等，不使用 `min(signed_expire_time, redis_expire_time)` 掩盖不一致。若不相等，直接鉴权失败并记录内部异常。修改短 Token 有效期时必须同时重新签发 v3，不能只改 Redis。kid 使用 1 字节编号；验签端保留所有仍可能对应未过期 Token 的有效密钥，某个 kid 仅在其最后签发 Token 超过最大有效期后停用和复用。

### 决策与范围纪律

安全替代方案及风险应明确提出一次；用户明确最终选型后，立即把它视为硬约束并全文传播，不要在后续每轮重复争论。如果用户明确把日志/MQ 凭证整改等问题判定为“无所谓、先不改”，应记录为本次范围外，不得偷偷写回实施计划；只有用户重新打开该范围时再处理。

## 文档一致性与交付校验

安全参数一旦收口（例如从“22 字符 Base64URL”改成“32 字符 hex”），必须同步检查技术方案、对比表、伪代码、前置调研、上线步骤、灰度条件和回滚说明，不能只修改用户点名的一段。回读时做正向与负向断言：目标数字/格式存在，旧数字/格式只允许出现在明确的备选方案对比中。

交付飞书文档链接时，直接复制 `docs +create/+update` 返回的 URL，不手工重写 token；若链接或可见性被用户质疑，先核对原始返回 URL 和文档当前内容，再继续解释方案。
