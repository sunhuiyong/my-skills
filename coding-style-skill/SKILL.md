---
name: coding-style-skill
description: Golang代码规范参考与示例。用于指导 AI 编写符合内部Golang框架编程语言风格的代码，包括命名、注释、格式、错误处理等。适用于需要自动化生成、审查或学习代码规范的场景。
---

# Coding Style Skill

本技能提供编程代码规范指南，聚焦于生产环境中的最佳实践。

## 使用方式

### Golang 详细规范与代码示例请参考：[references/golang-style.md](references/golang-style.md)

- **命名规范**：包、变量、函数、常量的命名约定
- **注释规范**：公开 API 注释、复杂逻辑说明
- **项目结构**：标准分层架构和文件组织
- **错误处理**：统一错误定义和处理模式
- **日志规范**：结构化日志（zap）的使用
- **配置管理**：TOML 配置文件管理
- **依赖注入**：Wire 的使用方法
- **并发编程**：errgroup、sync.Once
- **测试规范**：表驱动测试和 Mock 使用
- **常用工具**：cast、lo 等工具库

## 扩展建议

如需其他语言规范（Python、Java、TypeScript 等），可在 `references/` 目录添加对应的规范文档。
