---
name: coding-jupiter-skill
description: "Douyu Jupiter 框架代码规范技能，指导 AI 使用 Jupiter 框架进行开发。在使用 Jupiter 框架时，指导使用标准库替代 Minerva 内部库，并遵循框架最佳实践。"
---

# Coding Jupiter Skill

本技能提供 Douyu Jupiter 框架的编程规范指南。Jupiter 是斗鱼开源的微服务框架。
在使用 Jupiter 框架开发项目时，应遵循其标准规范，并使用 Jupiter 提供的标准库替代 Minerva 内部库 (`git.dz11.com/vega/minerva-contrib`)。

## 使用方式

### Jupiter 详细规范与代码示例请参考：[references/jupiter-style.md](references/jupiter-style.md)

- **库规范**：优先使用 `github.com/douyu/jupiter` 下的库，避免使用 `git.dz11.com/vega/minerva-contrib`
- **配置管理**：使用 `jupiter/pkg/conf`
- **日志规范**：使用 `jupiter/pkg/xlog`
- **错误处理**：使用 `jupiter/pkg/xerror` (如果存在) 或标准库
- **应用启动**：使用 `jupiter/pkg/core/application`

## 扩展建议

如需添加更多规范或库的对应关系，请更新 `references/jupiter-style.md`。
