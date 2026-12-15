# 从本地 XML 创建飞书文档的实战注意事项

适用场景：已经整理好了本地 Docx XML / 飞书 XML 内容，需要用 `lark-cli docs +create` 创建文档，并立即回读校验。

## 1. `--content @file` 只能用当前工作目录下的相对路径

本次实测：

```bash
lark-cli docs +create --api-version v2 --as user --doc-format xml \
  --content @/absolute/path/to/file.xml --json
```

会返回：

- `type: validation`
- `subtype: invalid_argument`
- `message` 明确指出：`--file must be a relative path within the current directory`

可行做法：

- 把命令的工作目录切到 XML 所在目录的上级目录；然后用相对路径
- 或者先 `cd` 到目标目录，再执行 `--content @tmp/file.xml`

本次成功命令形态：

```bash
cd /path/to/repo
lark-cli docs +create --api-version v2 --as user --doc-format xml \
  --content @tmp/feed-audit-feishu-doc.xml --json
```

## 2. 创建后立刻回读，不要只信 create 成功

推荐固定流程：

1. `docs +create --api-version v2`
2. 记录返回的 `document_id` / `url` / `revision_id`
3. 如果创建内容里包含 `<whiteboard>`，记录 `new_blocks` 中返回的 `block_token`
4. 立刻执行：

```bash
lark-cli docs +fetch --api-version v2 --as user --doc <document_id> --json
```

验证点：

- 标题是否正确
- 关键章节是否落盘
- `<whiteboard>` 是否被保留，并带有实际 token
- `revision_id` 是否与 create 返回一致或按预期变化

## 3. 画板 / Mermaid 的校验方式

当 XML 中插入：

```xml
<whiteboard type="mermaid">...</whiteboard>
```

创建成功后，回包里通常会出现：

- `new_blocks[].block_type = "whiteboard"`
- `new_blocks[].block_token = "..."`

随后 `docs +fetch` 返回的内容里，白板块会从内联创建形态变成带 token 的形态，例如：

```xml
<whiteboard token="..." type="mermaid">...</whiteboard>
```

这说明文档里已经真正创建了白板实体，不只是原始 XML 文本被保存。

## 4. 推荐给 agent 的最小闭环

当任务是“把系统设计内容写入飞书文档”时，优先采用下面闭环：

1. 本地生成 XML 文件
2. 用相对路径执行 `docs +create --api-version v2 --as user --doc-format xml --content @relative/path.xml`
3. 保存返回的 doc token / URL / whiteboard token
4. `docs +fetch --api-version v2 --as user --doc <token>` 回读
5. 再向用户报告“已写入并校验成功”

## 5. 本次任务确认过的返回信号

成功 create 时可见：

- `ok: true`
- `data.document.document_id`
- `data.document.url`
- `data.document.new_blocks`（若有画板）

成功 fetch 时可见：

- `ok: true`
- `data.document.content`
- `data.document.revision_id`

因此，面向未来类似任务时，不要在 create 成功后就停止；应把 fetch 视为交付闭环的一部分。