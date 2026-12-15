# workspace.yaml Schema

## 完整带注释示例

```yaml
# workspace.yaml — 虚拟项目声明式描述文件
# 由 vp-init 生成，vp-sync 刷新，vp-update 修改

name: <project-name>                    # 必填：虚拟项目名，与目录名一致
purpose: <一句话描述项目目标>             # 必填：项目用途描述
created_at: "YYYY-MM-DD"                # 自动生成：创建日期
updated_at: "YYYY-MM-DD"                # 自动更新：最后修改日期

repos:
  - name: <子目录名/basename>           # 必填：子目录名称
    path: <子目录相对路径>               # 必填：相对于虚拟项目根的路径（通常等于 name）
    mode: worktree | symlink            # 必填：链接模式
    branch: <当前分支名>                 # 必填：开发分支（worktree 实际检出的分支）
    live: <测试环境分支>                 # 可选：测试/部署分支名（vp-deploy 目标分支）
    main_repo: <主仓库相对路径>          # 自动生成：相对于 $HOME/Project/git.dz11.com 的路径
    remote: <origin URL>                # 自动生成：远程仓库地址
    codegraph: required | optional | no # 可选：是否启用 CodeGraph 索引，默认 optional

artifacts:                              # 工件目录声明
  spec: openspec/                       # OpenSpec 需求设计产物
  raw: raw/                             # 原始材料（Word、mock 数据等）
  reports: reports/                     # 可选：报告产出目录
```

## 字段详解

| 字段 | 层级 | 必填 | 说明 |
|------|------|------|------|
| `name` | 顶层 | 是 | 虚拟项目目录名 |
| `purpose` | 顶层 | 是 | 项目描述，供 AGENTS.md 和 AI 上下文使用 |
| `created_at` | 顶层 | 自动 | ISO 日期，vp-init 时写入 |
| `updated_at` | 顶层 | 自动 | ISO 日期，任何 vp-* 命令修改后更新 |
| `repos[].name` | 子仓 | 是 | 子目录 basename |
| `repos[].path` | 子仓 | 是 | 相对路径（通常等于 name） |
| `repos[].mode` | 子仓 | 是 | `worktree` 或 `symlink` |
| `repos[].branch` | 子仓 | 是 | 开发分支名 |
| `repos[].live` | 子仓 | 否 | 测试环境分支（vp-deploy 需要此字段） |
| `repos[].main_repo` | 子仓 | 自动 | 主仓库路径（相对 git.dz11.com 根） |
| `repos[].remote` | 子仓 | 自动 | origin URL |
| `repos[].codegraph` | 子仓 | 否 | CodeGraph 索引策略 |
| `artifacts` | 顶层 | 否 | 工件目录映射 |

## 生成规则

- `vp-init` 完成后**必须**生成 `workspace.yaml`
- `vp-sync` 从磁盘实际状态重新生成（覆盖旧文件）
- `vp-update` 添加/移除仓库后更新对应条目
- `updated_at` 在任何修改操作后自动更新为当天日期
- `main_repo` 通过 `git rev-parse --path-format=absolute --git-common-dir` 或 `readlink` 推断
- `remote` 通过 `git -C <path> remote get-url origin` 获取

## 实际样例

```yaml
name: member-harmony-tencent-face
purpose: 会员鸿蒙适配与腾讯人脸实名认证支持
created_at: "2026-05-29"
updated_at: "2026-05-29"

repos:
  - name: common-biz-java
    path: common-biz-java
    mode: worktree
    branch: feature/tencent-face
    live: live
    main_repo: wsd/ms/member/common-biz-java
    remote: git@git.dz11.com:wsd/ms/member/common-biz-java.git
    codegraph: required
  - name: member-center-app-java
    path: member-center-app-java
    mode: worktree
    branch: feature/tencent-face
    live: live
    main_repo: wsd/ms/member/member-center-app-java
    remote: git@git.dz11.com:wsd/ms/member/member-center-app-java.git
    codegraph: required
  - name: membercore-srv-java
    path: membercore-srv-java
    mode: symlink
    branch: master
    main_repo: wsd/ms/member/membercore-srv-java
    remote: git@git.dz11.com:wsd/ms/member/membercore-srv-java.git
    codegraph: optional

artifacts:
  spec: openspec/
  raw: raw/
  reports: reports/
```
