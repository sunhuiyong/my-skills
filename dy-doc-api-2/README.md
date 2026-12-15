# 斗鱼GO语言服务API接口文档规范

> 使用 AI 助手生成 Go 服务 API 接口文档的规范与流程说明。

## 📖 简介

该模块提供一套标准化的 API 接口文档编写规范，包含接口入口定位、请求/响应参数梳理、基础信息说明、对接人获取与示例编写等步骤，确保文档清晰一致。

## 📁 目录结构

```
dy-doc-go-api/
├── README.md                  # 项目说明文档
├── SKILL.md                   # 规范定义与步骤说明
├── references/
│   └── doc-demo.md            # 接口文档模板示例
└── scripts/
    └── anchor.sh              # 获取接口定义行作者的脚本
```

## 🔧 依赖

- Bash（用于执行 `scripts/anchor.sh`）

## 🚀 使用方法

### 作为 AI Skill 使用

将本技能集成到 AI 编程助手中，使其在生成接口文档时遵循规范：

```
生成 Go 服务 API 接口文档时，请遵循 dy-doc-go-api 的规范
```

### 手动参考

1. 阅读 `SKILL.md` 获取完整步骤与注意事项。
2. 按模板 `references/doc-demo.md` 编写接口文档。
3. 使用脚本补全对接人信息：

```
bash skills/dy-doc-go-api/scripts/anchor.sh <文件路径> <行号>
```

## 📚 内容概览

- 接口入口定位与路由前缀判定（/mgapi、/wgapi、通用）
- 请求参数/响应参数梳理与字段说明
- 接口基础信息（方法、Content-Type、登录、分页、缓存、CSRF）
- 文档格式要求（Markdown 无语言标记、换行规范）
- curl 请求示例编写规范

## 🔧 适用场景

- Go 服务新增或改造 API 接口，需要补齐对外文档
- 使用 AI 助手批量生成接口文档，确保一致性
- 团队内统一接口文档格式与审核标准
