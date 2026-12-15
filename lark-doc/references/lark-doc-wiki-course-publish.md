# 将本地课程归纳发布到个人飞书知识库

适用于：用户有一组本地 HTML/Markdown 课程，希望先归纳为一篇知识总览，再发布到个人 Wiki 文档；原始 HTML 是否作为聊天附件交付，和 Wiki 正文发布分开处理。

## 推荐流程

1. **先提取课程结构，再综合重组。** 从每课 `<title>`、`<h1>`、`<h2>` 提取课次、主题和章节数，按概念递进关系重组；不要把多篇 HTML 直接机械拼接成一篇长文。
2. **准备飞书 XML Block 片段。** 使用 `<title>`、章节标题、段落、表格、检查项和官方链接。知识总览通常包含：知识地图、逐课索引、统一概念模型、关键流程、架构选型、实现要点、安全基线、上线检查表和规范索引。
3. **正确校验 XML 片段。** 飞书正文允许多个顶层 Block，因此直接 `ElementTree.parse(file)` 会报 `junk after document element`。校验时添加临时虚拟根节点：

   ```bash
   python3 -c 'import xml.etree.ElementTree as ET; s=open("content.xml",encoding="utf-8").read(); ET.fromstring("<root>"+s+"</root>"); print("XML_FRAGMENT_VALID")'
   ```

   虚拟根仅用于本地校验，不写入飞书。
4. **用用户身份在个人知识库建节点。** 用户明确要求“我的知识库/个人文档库”时，优先：

   ```bash
   lark-cli wiki +node-create --space-id my_library --title "标题" --obj-type docx --as user --format json
   ```

   先用 `--dry-run` 获取实际 `missing_scopes`，按错误返回的最小 scope 增量授权，不预先申请宽权限。一次成功实践中创建链路要求 `wiki:node:create` 与 `wiki:space:read`；仍应以当前 CLI 错误为准。
5. **使用返回的 `obj_token` 写正文。** 新建空节点后，通过 Docs 写入：

   ```bash
   lark-cli docs +update --doc '<obj_token>' --command overwrite \
     --doc-format xml --content @content.xml --as user --format json
   ```

   `@file` 必须是当前工作目录下的相对路径。新节点为空时 `overwrite` 合理；不要把此模式无条件套到含评论、图片或既有内容的文档。
6. **Fresh read 验证。** 至少完成三项：
   - `docs +fetch --scope outline --max-depth 2 --detail with-ids`：检查标题层级和章节齐全；
   - `docs +fetch --scope keyword --keyword '关键术语1|关键术语2|规范编号'`：检查核心内容、表格/检查项和链接可检索；
   - `wiki +node-get`：确认 owner、标题、node token、obj token 和目标 space。
7. **交付时使用 Wiki URL。** 对用户给出 `wiki/<node_token>` 链接；`docx/<obj_token>` 可作为底层文档地址，但知识库入口优先 Wiki URL。

## 原始 HTML 的聊天交付

如果用户还要求“在当前飞书聊天直接点开 HTML”，知识库正文发布与聊天附件交付应并行处理：在最终消息中用 `MEDIA:/绝对路径/课程.html` 发送 HTML 文件，不要因为已创建 Wiki 文档就省略用户点名要的独立 HTML。不要为此额外生成 PDF。

## 验证清单

- 用户身份为 `--as user`，owner 是目标用户；
- Wiki 节点和 Docs 正文都写入成功；
- 标题没有在文档开头重复；
- 课程索引覆盖全部课次；
- 官方链接、表格、代码块、checkbox 可通过 fresh fetch 找到；
- 用户要求的独立 HTML 已在聊天作为附件发送；
- 未生成用户明确拒绝的格式（例如 PDF）。
