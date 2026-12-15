---
name: weekly-duty-report-cli
description: "基于飞书 CLI 生成值班周报并写入飞书电子表格。从平台服务组-告警群拉取告警消息，解析、去重、筛选后写入飞书知识库中的周报电子表格（新建 sheet）。触发词：值班周报、告警周报、生成周报、weekly report、duty report、告警汇总。"
version: 1.0.0
author: Platform Service Group
tags: [feishu, lark-cli, report, alert, automation, sheets]
---

# 值班周报生成 Skill（lark-cli 版）

基于 `lark-cli` 从「平台服务组-告警群」拉取告警消息，解析汇总后在飞书知识库周报电子表格中**新建一个 sheet** 写入本周值班数据。

## 前置依赖

- `lark-cli`（已安装并配置）
- 相关 Skills：[lark-shared](../lark-shared/SKILL.md)、[lark-im](../lark-im/SKILL.md)、[lark-sheets](../lark-sheets/SKILL.md)

> **CRITICAL — 开始前 MUST 先读取 [`../lark-shared/SKILL.md`](../lark-shared/SKILL.md) 确认认证状态。**

## 输入

| 参数         | 说明                              | 示例                                                            |
| ------------ | --------------------------------- | --------------------------------------------------------------- |
| 时间范围     | start_date ~ end_date（精确到天） | 2026-04-06 ~ 2026-04-10                                         |
| 周报文档 URL | 飞书电子表格                      | `https://douyu666.feishu.cn/sheets/YFB3sP3uOhr3wXt3j4YcuIl0nHf` |
| 群聊名称     | 默认「平台服务组-告警群」         | —                                                               |

## 输出

- 在目标电子表格中**新建一个工作表**，sheet 名格式：`值班人姓名MMDD-MMDD`（如 `孙会勇0406-0410`）
- 工作表前 18 行为「核心服务运行状况」表头，第 19 行为「二、本周告警异常记录」，第 20 行起填充告警数据（每条告警 6 行）

---

## 执行流程

### Step 1：提取 Spreadsheet Token

从 URL 中直接提取 `spreadsheet_token`（URL 最后一段路径）：

```bash
# 从 sheets URL 提取 spreadsheet_token
# 例如 https://douyu666.feishu.cn/sheets/YFB3sP3uOhr3wXt3j4YcuIl0nHf
# spreadsheet_token = YFB3sP3uOhr3wXt3j4YcuIl0nHf
```

> 如果用户提供的是 `/wiki/` 链接，需先通过 `lark-cli wiki spaces get_node --params '{"token":"<wiki_token>"}'` 解析得到真实的 `spreadsheet_token`。

### Step 2：读取历史周报模板

```bash
# 3. 获取表格信息（找到已有 sheet 列表）
lark-cli sheets +info --spreadsheet-token "<spreadsheet_token>"

# 4. 读取最近一个周报 sheet 的前 30 行，了解表头和格式
lark-cli sheets +read --spreadsheet-token "<spreadsheet_token>" \
  --range "<最近sheet_id>!A1:J30"
```

> 从历史 sheet 中提取表头结构、合并单元格规律、列宽等信息作为模板参考。

### Step 3：定位告警群并拉取消息

#### 3.1 获取告警群 chat_id

首次使用需搜索，后续可复用已知 `chat_id`：

```bash
# 搜索告警群（仅首次需要）
lark-cli im +chat-search --query "平台服务组-告警群"
# 返回 chat_id: oc_xxx
```

> **chat_id 缓存策略**：搜索到 `chat_id` 后，Agent 应记住该值在后续步骤中直接使用，避免重复搜索。
> 如果用户明确提供了 `chat_id`（如 `oc_xxx`），直接使用，跳过搜索。

#### 3.2 分页拉取全量消息

```bash
# 拉取指定时间范围的消息（第一页）
lark-cli im +chat-messages-list --chat-id oc_xxx \
  --start "2026-04-06T00:00:00+08:00" \
  --end "2026-04-11T00:00:00+08:00" \
  --sort asc --page-size 50

# 循环翻页直到 has_more=false
lark-cli im +chat-messages-list --chat-id oc_xxx \
  --start "2026-04-06T00:00:00+08:00" \
  --end "2026-04-11T00:00:00+08:00" \
  --sort asc --page-size 50 --page-token "<page_token>"
```

> **必须翻页拉取全部消息**，直至 `has_more=false`。告警群消息量大，通常需要多次翻页。

### Step 4：解析与处理告警数据

#### 4.1 有效告警识别

- **仅处理**：以 `告警x1!` 开头的告警卡片消息（`msg_type=interactive`）
- **忽略**：日常业务告警（如"推送审核环比"类监控、用户输入不合规触发的正常告警）
- **精简与剔除静默告警**：如果一条告警**没有产生任何人员回复**或**跟进通知**，即使最终自动恢复，也请从结果中**直接剔除**，只保留有实际处理互动的有效告警。

#### 4.2 告警合并与去重

- **时间合并**：同一时间段（5 分钟内）、同一服务模块的多条告警合并为一条记录，标题用换行拼接
- **内容去重**：告警标题、服务模块、告警时间完全相同的记录只保留一条

#### 4.3 关联上下文

将以下消息关联到对应告警：

- **跟进通知**：包含"开始跟进"的消息 → 提取响应时间和处理人
- **告警解除**：包含"告警解除"的消息 → 提取恢复时间
- **回复消息**：告警消息的 thread 回复 → 提取原因和处理方案

```bash
# 如果告警消息有 thread_id，拉取回复内容
lark-cli im +threads-messages-list --thread omt_xxx --sort asc
```

#### 4.4 提取原始告警描述

从告警卡片消息中提取原始正文，用于填入"告警描述"字段：

```python
import re
def extract_card_body(content):
    """从 <card> 格式中提取正文，去除 Markdown 格式"""
    body = re.sub(r'^<card[^>]*>\n?', '', content)
    body = re.sub(r'\n?</card>\s*$', '', body)
    body = body.replace('**', '')  # 去掉加粗标记
    body = re.sub(r'\[([^\]]+)\]\([^\)]+\)', r'\1', body)  # [text](url) → text
    return body.strip()
```

> **重要**：告警描述不得使用 AI 生成的摘要，必须是原始卡片内容。

#### 4.5 告警分类（影响范围）

根据告警标题关键字识别影响范围：

| 关键字                        | 影响范围       |
| ----------------------------- | -------------- |
| yuba、鱼吧                    | 鱼吧           |
| mroom、关播推荐               | 关播推荐       |
| mcenter、个人中心             | 个人中心       |
| activity                      | 活动           |
| vod、点播                     | 点播           |
| lstream、newplay、拉流        | 拉流           |
| prop-mall、道具商城           | 道具商城       |
| IM、msgway、messager          | IM             |
| growth、ad-platform、渠道外投 | 渠道外投       |
| 其他                          | 根据服务名推断 |

### Step 5：构建表格数据

每条告警占 **6 行**，列映射如下（A~J 列）：

#### 第 1 行：告警标题

| 列  | 内容                                                     |
| --- | -------------------------------------------------------- |
| A   | 告警标题全文（`告警x1! 华为云:xxx`），多条合并时换行分隔 |

#### 第 2 行：时间信息

| 列  | 字段           | 填充规则                                                                        |
| --- | -------------- | ------------------------------------------------------------------------------- |
| A   | "告警开始时间" | 固定标签                                                                        |
| B   | 具体时间       | 告警卡片中的告警时间，精确到分钟（去掉秒）                                      |
| E   | "告警响应时间" | 固定标签                                                                        |
| F   | 具体时间       | 优先：跟进通知"开始跟进"时间 > 首条回复时间 > 留空                              |
| G   | "告警恢复时间" | 固定标签                                                                        |
| H   | 具体时间       | **必须填写**：告警解除消息时间 > 最后一条相关回复时间 > 告警时间+30分钟（兜底） |

> **重要**：告警恢复时间不允许留空。如果没有明确的告警解除消息，按以下优先级兜底：
>
> 1. 最后一条表明问题已解决的回复时间
> 2. 告警开始时间 + 30 分钟（作为默认恢复时间）

#### 第 3 行：处理信息

| 列  | 字段             | 填充规则                                                                                                             |
| --- | ---------------- | -------------------------------------------------------------------------------------------------------------------- |
| A   | "告警级别"       | 固定标签                                                                                                             |
| B   | 级别值           | "普通" 或 "严重"（标题含"严重"则为严重）                                                                             |
| C   | "处理人"         | 固定标签                                                                                                             |
| D   | 处理人姓名       | 优先：跟进通知名 > 首条实质回复名 > 告警责任人（若提取到数字ID，须从"告警域联络人"中解析或根据映射表替换为真实名字） |
| E   | "处理人响应时间" | 固定标签                                                                                                             |
| F   | 具体时间         | 与告警响应时间相同                                                                                                   |
| G   | "影响范围"       | 固定标签                                                                                                             |
| H   | 范围值           | 按告警分类表填写                                                                                                     |
| I   | "当前状态"       | 固定标签                                                                                                             |
| J   | 状态值           | 统一填写 **"已结束"**（已处理的告警才会出现在周报中）                                                                |

> **注意**："当前状态"统一为 **"已结束"**，不再使用"处理中"。未处理的告警已在 Step 4.1 中剔除。

#### 第 4 行：告警描述

| 列  | 字段       | 填充规则                                                                  |
| --- | ---------- | ------------------------------------------------------------------------- |
| A   | "告警描述" | 固定标签                                                                  |
| B   | 描述内容   | **直接使用飞书告警卡片的原始正文**（去掉 Markdown 加粗 `**`，链接取文本） |

> **CRITICAL — 告警描述必须是原始告警内容，不是 AI 总结。同时，要求清理文本中的数字 ID。**
> 内容格式示例（直接从飞书卡片提取）：
>
> ```
> 有1个报警。
> 告警域联络人：吴峰
> 责任人： @吴峰
> 日志链接：web-go-log
> 触发条件：[3]>1
> 消息： 错误日志总数达到阈值，请关注。
> 告警时间： 2026-04-06 09:02:08
>
> [count]  █ █ █ █ █         50%  3
> [msg]   gugu_joint_operation_send dealOneAward
>
> 查看告警工单页
> ```
>
> 提取规则：
>
> 1. 从 `<card title="...">` 和 `</card>` 之间取正文。
> 2. 去掉 `**`（Markdown 加粗标记）。
> 3. 将 `[text](url)` 形式的链接替换为纯文本 `text`。
> 4. **清理数字 ID**：对提取出文本中的 `@数字` 或 `责任人: 数字`（如 1262，104 等）执行正则搜索和替换，转为对应的真实姓名（吴峰，熊超等）以保持可读性。
> 5. 保留柱状图（`█`）、计数、消息等所有原始内容。

#### 第 5 行：原因

| 列  | 字段     | 填充规则                                     |
| --- | -------- | -------------------------------------------- |
| A   | "原因"   | 固定标签                                     |
| B   | 原因内容 | **总结性原因**（从对话提炼，非原始聊天内容） |

常见原因模板：

- 依赖下游接口发布代码导致
- 请求 xxx 超时，已自动恢复
- 文本含有敏感词 / 风控拦截
- 服务发布 / 突发流量
- 查询请求 cancel / xxx 服务 CPU 过高

#### 第 6 行：处理方案

| 列  | 字段             | 填充规则       |
| --- | ---------------- | -------------- |
| A   | "处理方案和进度" | 固定标签       |
| B   | 方案内容         | 总结性处理结果 |

处理方案模板：

- 业务正常告警 → "业务正常告警，可忽略" 或 "业务正常，可忽略"
- 自动恢复 → "自动恢复"
- 代码发布 → "代码发布" 或 "服务发布"
- 扩容处理 → "已扩容"
- 代码优化 → "已优化"

### Step 6：复制历史 Sheet（继承完整格式）

**不要用 `addSheet` 从零创建**。使用 `copySheet` 复制最近一期周报 sheet，这样列宽、行高、背景色、字体、边框等所有样式都会自动继承，无需手动逐一设置。

```bash
# 7. 复制最近的历史 sheet（Step 2 中读取的那个）
lark-cli api POST /open-apis/sheets/v2/spreadsheets/<spreadsheet_token>/sheets_batch_update \
  --data '{
    "requests": [{
      "copySheet": {
        "source": {"sheetId": "<最近历史sheet_id>"},
        "destination": {"title": "孙会勇0406-0410"}
      }
    }]
  }'
# 返回 replies[0].copySheet.properties.sheetId → 记为 <new_sheet_id>
```

> **关键优势**：`copySheet` 会完整复制源 sheet 的所有格式（列宽/行高/背景色/字体/边框/合并单元格），
> 只需覆写数据内容，不再需要手动设置合并、样式、列宽。

### Step 7：覆写数据到复制的 Sheet

`copySheet` 已继承历史 sheet 的全部数据和格式，现在只需**覆写变化的内容**：

#### 7.1 覆写标题行（R1）

```bash
# 覆写 R1 标题（日期范围更新）
lark-cli sheets +write --spreadsheet-token "<spreadsheet_token>" \
  --range "<new_sheet_id>!A1:A1" \
  --values '[["研发中心-平台服务组监控值班周报(04.06-04.10)"]]'
```

#### 7.2 覆写服务状态（R4:E18）

前 18 行的服务状态（D 列）和备注（E 列）继承自历史 sheet，需更新为本周数据：

```bash
# 覆写 D4:E18（服务状态 + 备注列）
lark-cli sheets +write --spreadsheet-token "<spreadsheet_token>" \
  --range "<new_sheet_id>!D4:E18" \
  --values '[["正常",null],["正常",null],...]'
```

#### 7.3 写入告警数据（R20 起）

从第 20 行开始写入告警数据，每条告警 6 行。**时间值写字符串**（`"yyyy/M/d H:mm"` 格式）：

```bash
# 写入告警数据（R20 到最后一条告警的末尾行）
lark-cli sheets +write --spreadsheet-token "<spreadsheet_token>" \
  --range "<new_sheet_id>!A20:J43" \
  --values '[
    ["告警x1! 华为云:xxx",null,null,null,null,null,null,null,null,null],
    ["告警开始时间","2026/4/6 9:02",null,null,"告警响应时间","2026/4/6 9:05","告警恢复时间","2026/4/6 9:30",null,null],
    ["告警级别","普通","处理人","张三","处理人响应时间","2026/4/6 9:05","影响范围","鱼吧","当前状态","已结束"],
    ["告警描述","有1个报警。\n告警域联络人：吴峰\n...",null,null,null,null,null,null,null,null],
    ["原因","请求超时，已自动恢复",null,null,null,null,null,null,null,null],
    ["处理方案和进度","自动恢复",null,null,null,null,null,null,null,null]
  ]'
```

#### 7.4 清除残余数据

复制的 sheet 可能包含历史告警数据（从告警数据末尾行+1 到 sheet 末尾），需要用 null 清空：

```bash
# 清空残余行（从最后一条告警的下一行到 sheet 末尾）
lark-cli sheets +write --spreadsheet-token "<spreadsheet_token>" \
  --range "<new_sheet_id>!A44:J103" \
  --values '[[null,null,...], ...]'  # 全部填 null
```

> **注意**：`sheets +write` 的 `--values` 单次最多 5000 行。如数据较多，分批写入。

### Step 8：清理残余合并区域

`copySheet` 继承了历史 sheet 的所有合并单元格。清空残余数据后，对应的合并区域也需要取消：

```bash
# 取消残余区域的合并（从最后一条告警的下一行到 sheet 末尾）
# 先读取 sheet 的所有 merges，筛选出超过告警数据范围的 merge regions
lark-cli sheets +info --spreadsheet-token "<spreadsheet_token>"
# 从 merges 中找出 startRowIndex >= 最后告警行 的合并区域

# 逐个取消合并
lark-cli api POST /open-apis/sheets/v2/spreadsheets/<spreadsheet_token>/unmerge_cells \
  --data '{"range":"<new_sheet_id>!A44:J49"}'
```

> **建议用 Python 脚本批量处理**：读取所有 merges → 筛选范围外的 → 循环调用 `unmerge_cells`。
> 合并区域内已有的告警数据行不需要改动，`copySheet` 已正确继承。

#### 8.2 设置新告警区域合并（如有新增行）

如果本周告警数量与历史 sheet 不同，新增的告警行需要补充合并：

```bash
# 每条告警 6 行的合并规则：
# 第 1 行（标题）：A~J 全行合并
# 第 2 行（时间）：B~D 合并、H~J 合并
# 第 4 行（描述）：B~J 合并
# 第 5 行（原因）：B~J 合并
# 第 6 行（方案）：B~J 合并

lark-cli api POST /open-apis/sheets/v2/spreadsheets/<spreadsheet_token>/merge_cells \
  --data '{"range":"<new_sheet_id>!A20:J20","mergeType":"MERGE_ALL"}'
```

> 仅当新告警行数 > 历史告警行数时才需要补充合并。
> 如果新告警行数 ≤ 历史告警行数，`copySheet` 继承的合并已经覆盖。

---

## 时间处理

- 时区：`Asia/Shanghai`
- **写入格式：字符串 `"yyyy/M/d H:mm"`**，不是 Excel 序列号。飞书 Sheets formatter API 不支持含时间的日期格式（`HH:mm` 部分返回 90204 错误），因此直接写入格式化字符串。
- 示例：`2026-04-06 09:02:00` → `"2026/4/6 9:02"`
- 拉取消息时 `--end` 额外加一天（确保覆盖到 end_date 当天结束）

```python
# Python 转换示例
from datetime import datetime
def to_display_time(dt_str):
    """转换为飞书表格显示格式 yyyy/M/d H:mm"""
    dt = datetime.strptime(dt_str, '%Y-%m-%d %H:%M:%S')
    return f"{dt.year}/{dt.month}/{dt.day} {dt.hour}:{dt.minute:02d}"
```

## 数据质量检查清单

在写入表格前，对汇总数据做以下检查：

- [ ] **无未处理告警**：所有告警均有处理人或回复记录
- [ ] **无重复告警**：同标题+同服务+同时间段的告警合并为一条
- [ ] **恢复时间已填**：每条告警的"告警恢复时间"不为空
- [ ] **状态统一为"已结束"**：不出现"处理中"
- [ ] **影响范围已填**：每条告警有对应的影响范围
- [ ] **时间精度正确**：所有时间精确到分钟，秒为 00

## 注意事项

1. **URL 类型识别**：`/sheets/` 链接可直接提取 token；`/wiki/` 链接需通过 `wiki spaces get_node` 解析真实 spreadsheet_token
2. **消息翻页**：告警群消息量大，必须循环翻页直到 `has_more=false`
3. **告警恢复时间必填**：如无告警解除消息，使用最后回复时间或告警时间+30分钟兜底
4. **当前状态为"已结束"**：未处理的告警已剔除，保留的都是已结束状态
5. **去重优先于合并**：先去重完全相同的告警，再做时间窗口内的合并。精简要求：没有收到回复或跟进（属于静默恢复）的告警应全部滤除。
6. **描述完整性**：告警描述必须是飞书告警卡片的**原始正文**（去 Markdown 格式后），必须将类似 `@1262`、`104` 等员工 ID 替换为具体的姓名，不得使用 AI 总结替代原始内容。
7. **原因提炼**：从对话中提取总结，而非复制原始聊天内容
8. **空单元格用 null**：空白单元格写 `null` 而非空字符串 `""`，与飞书表格原生行为一致
9. **时间用字符串格式**：时间值写入 `"yyyy/M/d H:mm"` 格式字符串（如 `"2026/4/6 9:02"`）。飞书 formatter API 不支持含时间的日期格式（返回 90204），所以直接写字符串
10. **用 copySheet 而非 addSheet**：复制最近历史 sheet 继承所有格式（列宽/行高/背景色/字体/边框/合并），只覆写数据，不手动设置样式
11. **清理残余数据**：copySheet 会带上历史告警数据，需将超出本周告警范围的行清空（写 null）并取消合并
12. **合并用 `/merge_cells` 端点**：不是 `sheets_batch_update` 的 `mergeCells` 操作，后者会返回 90204 错误
13. **取消合并用 `/unmerge_cells`**：清理残余合并区域时使用
14. **Sheet 命名格式**：`值班人姓名+MMDD-MMDD`（如 `孙会勇0406-0410`），与历史 sheet 一致
15. **重命名 sheet 用 `sheets_batch_update` 的 `updateSheet`**：`PUT /properties` 会修改电子表格标题而非工作表标题
16. **样式 API range 格式**：必须包含起止单元格（如 `sheetId!B21:B21`），单个单元格写法（`sheetId!B21`）返回 90202 错误

## API 速查

| 操作             | 命令                                                                                                                                                                     |
| ---------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| 解析 wiki token  | `lark-cli wiki spaces get_node --params '{"token":"<wiki_token>"}'`（仅 `/wiki/` 链接需要）                                                                              |
| 搜索群聊         | `lark-cli im +chat-search --query "<群名>"`                                                                                                                              |
| 拉取群消息       | `lark-cli im +chat-messages-list --chat-id oc_xxx --start ... --end ...`                                                                                                 |
| 拉取 thread 回复 | `lark-cli im +threads-messages-list --thread omt_xxx`                                                                                                                    |
| 获取表格信息     | `lark-cli sheets +info --spreadsheet-token "<token>"`                                                                                                                    |
| 读取 sheet 数据  | `lark-cli sheets +read --spreadsheet-token "<token>" --range "<sheetId>!A1:J30"`                                                                                         |
| 复制工作表       | `lark-cli api POST /open-apis/sheets/v2/spreadsheets/<token>/sheets_batch_update --data '{...copySheet...}'`                                                             |
| 重命名工作表     | `lark-cli api POST /open-apis/sheets/v2/spreadsheets/<token>/sheets_batch_update --data '{"requests":[{"updateSheet":{"properties":{"sheetId":"...","title":"..."}}}]}'` |
| 删除工作表       | `lark-cli api POST /open-apis/sheets/v2/spreadsheets/<token>/sheets_batch_update --data '{"requests":[{"deleteSheet":{"sheetId":"..."}}]}'`                              |
| 写入数据         | `lark-cli sheets +write --spreadsheet-token "<token>" --range "<sheetId>!A1:J6" --values '[...]'`                                                                        |
| 合并单元格       | `lark-cli api POST /open-apis/sheets/v2/spreadsheets/<token>/merge_cells --data '{"range":"<sheetId>!A1:J1","mergeType":"MERGE_ALL"}'`                                   |
| 取消合并         | `lark-cli api POST /open-apis/sheets/v2/spreadsheets/<token>/unmerge_cells --data '{"range":"<sheetId>!A44:J49"}'`                                                       |
| 设置样式         | `lark-cli api PUT /open-apis/sheets/v2/spreadsheets/<token>/style --data '{"appendStyle":{"range":"...","style":{...}}}'`                                                |
