# 斗鱼图表（Mermaid）生成器

> 从文本描述或源代码创建 Mermaid 图表，支持多种图表类型与标准语法。

## 📖 简介

该模块用于指导 AI 助手根据用户描述或代码逻辑生成 Mermaid 图表代码，覆盖流程可视化、系统交互、数据建模、项目计划等常见场景。

## 📁 目录结构

```
dy-mermaid/
├── README.md                  # 项目说明文档
├── SKILL.md                   # 技能定义与使用指南
└── references/                # Mermaid 语法参考与示例
    ├── flowchart.md
    ├── sequence.md
    ├── class.md
    ├── gantt.md
    ├── er.md
    ├── pie.md
    └── mindmap.md
```

## 🔧 依赖

- 无运行时依赖（仅需 Mermaid 语法参考文档）

## 🚀 使用方法

### 作为 AI Skill 使用

在用户请求生成图表时调用该技能：

```
当用户需要流程图/时序图/类图等图表时，请使用 dy-mermaid 生成 Mermaid 代码
```

### 手动参考

1. 根据需求确定图表类型。
2. 查阅 `references/` 中对应语法文档。
3. 按规范编写 Mermaid 代码并校验语法。

## 📚 支持的图表类型

- 流程图（flowchart）
- 时序图（sequenceDiagram）
- 类图（classDiagram）
- 甘特图（gantt）
- ER 图（erDiagram）
- 饼图（pie）
- 思维导图（mindmap）

## 🖼️ 示例图

![图表样本](图表样本.png)

![操作图](操作图.png)

## 🔧 适用场景

- 将业务流程或系统交互可视化
- 从源代码梳理调用链路并生成图表
- 输出结构化 Mermaid 图表代码用于文档展示
