# Coding Jupiter Skill

> Douyu Jupiter 框架代码规范技能，指导 AI 使用 Jupiter 框架。

## 📖 简介

本技能专注于 Douyu Jupiter 框架的代码规范，提供完整的开发指南。涵盖项目结构、应用启动、配置管理、日志规范、错误处理以及从 Minerva 到 Jupiter 的库替代建议。

## ✨ 特性

- **框架规范**：遵循 Jupiter 框架的标准写法和最佳实践
- **库使用指南**：明确 Jupiter 标准库的使用方式，替代内部库
- **代码示例**：包含配置、日志、应用启动、并发控制等核心模块的示例

## 📁 项目结构

```
coding-jupiter-skill/
├── README.md                    # 项目说明文档
├── SKILL.md                     # 技能定义与使用指南
└── references/                  # 规范参考文档
    └── jupiter-style.md         # Jupiter 代码规范详细指南
```

## 🚀 使用方法

### 1. 安装技能

使用 `npx skills` 命令行工具将本技能添加到你的项目中：

```bash
npx skills add git@git.dz11.com:skills/platform/skills.git -skill coding-jupiter-skill
```

### 2. 作为 AI Skill 使用

将本技能集成到 AI 编程助手中，使其在生成代码或开发时自动遵循规范：

```
使用 Jupiter 框架开发一个新服务，请参考 coding-jupiter-skill 中的规范
```

### 3. 手动参考

开发者可直接查阅 `references/` 目录下的规范文档：

- **Jupiter 规范**：[references/jupiter-style.md](references/jupiter-style.md)

## 📚 内容概览

### Jupiter 规范包含

- **项目结构**：标准的 Jupiter 微服务分层架构
- **应用启动**：`jupiter.Application` 的使用
- **配置管理**：`jupiter/pkg/conf` 的使用
- **日志规范**：`jupiter/pkg/xlog` 的使用与结构化日志
- **库替代**：`git.dz11.com/vega/minerva-contrib` -> `github.com/douyu/jupiter`
- **并发编程**：推荐使用 `golang.org/x/sync/errgroup`

## 🔧 适用场景

- **新项目开发**：直接使用 Jupiter 框架开发新服务
- **代码迁移**：将旧项目从 Minerva 迁移到 Jupiter
- **代码审查**：确保代码遵循 Jupiter 框架规范
