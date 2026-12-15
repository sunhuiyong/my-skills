# 值班周报生成包（output）

此目录用于共享“平台服务组-告警群”值班周报生成能力，包含 Prompt、Skill 说明与生成脚本。

## 目录结构

- prompts/weekly_report_prompt.md
- skills/weekly_report_skill.md
- generate_report_xlsx.py
- requirements.txt
- 告警.xlsx
- report_records.json（由流程生成后放入）

## 依赖

- Python 3.12+
- openpyxl（生成 XLSX）
- pandas（用于生成 report_records.json 时的数据处理）
- Feishu MCP：feishu-mcp-msg（用于拉取群消息）

### 飞书 MCP 参考文档

飞书开放平台推出的 MCP（Model Context Protocol）能力，将传统接口调用升级为更适合大模型理解和执行的"工具化能力"。

| 文档                    | 链接                                                                                   |
| ----------------------- | -------------------------------------------------------------------------------------- |
| MCP 概述                | https://open.feishu.cn/document/uAjLw4CM/ukTMukTMukTM/mcp_integration/mcp_introduction |
| 个人调用远程 MCP 服务   | https://open.feishu.cn/document/mcp_open_tools/end-user-call-remote-mcp-server         |
| 远程 MCP 支持的工具列表 | https://open.feishu.cn/document/mcp_open_tools/supported-tools                         |

安装：

- pip install -r requirements.txt

## 使用

1. 生成 report_records.json（按 Prompt/Skill 流程从群里取数并解析）。
2. 将 report_records.json 放在此目录。
3. 运行 generate_report_xlsx.py 生成 XLSX。

> 注意：告警.xlsx 仍然必需，用于保证样式与合并单元格一致。
