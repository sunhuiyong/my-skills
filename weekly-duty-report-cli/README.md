# weekly-duty-report-cli

基于 `lark-cli` 的值班周报生成技能：从告警群筛选并汇总有效告警，复制历史周报工作表后写入本期数据，保留模板样式与布局。

## 使用

在 AI Agent 中提供周报周期和目标电子表格链接，例如：

```text
生成 2026-10-12 到 2026-10-18 的值班周报，写入 https://example.feishu.cn/sheets/<token>
```

目标表格必须由用户提供或在对话中明确指定；示例 URL 不能当作实际目标。省略周期时按技能规则询问或声明默认周期。

## 安装

全局技能路径：`~/.agents/skills/weekly-duty-report-cli/`。技能入口见 [SKILL.md](SKILL.md)，详细流程和告警规则分别见 [`references/workflow.md`](references/workflow.md) 与 [`references/alert-rules.md`](references/alert-rules.md)。

需要 `lark-cli` 和全局 `lark-shared`、`lark-im`、`lark-sheets` 技能。分页拉取脚本见 [`scripts/fetch_messages.py`](scripts/fetch_messages.py)。
