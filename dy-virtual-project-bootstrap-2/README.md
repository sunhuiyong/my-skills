# dy-virtual-project-bootstrap

虚拟项目全生命周期管理技能 —— 将多个 `git.dz11.com` 仓库聚合到统一工作区，通过 worktree（默认）或 symlink 模式实现多仓协同开发。

## 安装

```bash
npx skills add git@git.dz11.com:skills/platform/skills.git -skill dy-virtual-project-bootstrap
```

## 功能概览

| 命令 | 说明 |
|------|------|
| `vp-init` | 初始化虚拟项目，创建聚合工作区 |
| `vp-sync` | 同步子仓库（刷新/添加/移除） |
| `vp-commit` | 批量提交所有子仓变更 |
| `vp-push` | 批量推送所有子仓到远程 |
| `vp-deploy` | 合并开发分支到测试分支并推送 |

## 目录结构

```
dy-virtual-project-bootstrap/
├── SKILL.md                              # 技能主定义（触发词、路由、硬规则）
└── references/
    ├── cmd-vp-init.md                    # vp-init 命令详细步骤
    ├── cmd-vp-sync.md                    # vp-sync 命令详细步骤
    ├── cmd-vp-commit.md                  # vp-commit 命令详细步骤
    ├── cmd-vp-push.md                    # vp-push 命令详细步骤
    ├── cmd-vp-deploy.md                  # vp-deploy 命令详细步骤
    ├── workspace-yaml-schema.md          # workspace.yaml 字段定义与示例
    ├── agents-md-template.md             # AGENTS.md 骨架模板
    └── vp-init-worktree-steps.md         # worktree 创建的详细 git 命令
```

## 核心概念

### 固定目录约定

- **虚拟项目根**：`$HOME/Project/virtual-business/<project-name>`
- **真实仓库根**：`$HOME/Project/git.dz11.com/<group>/<repo>`

### 链接模式

| 模式 | 说明 |
|------|------|
| **worktree**（默认） | 使用 `git worktree` 在虚拟项目目录下检出指定分支 |
| symlink | 使用软链接指向主仓库；当目标分支 = 主仓当前分支时自动退化为此模式 |

### 源仓输入格式

支持多种格式输入，统一映射到本地 `$HOME/Project/git.dz11.com/` 下：

```
本地路径: $HOME/Project/git.dz11.com/wsd/ms/member/common-biz-java
HTTPS:    https://git.dz11.com/growth_rd/server/foo
SSH:      git@git.dz11.com:growth_rd/server/foo.git
指定分支: <地址> @ <branch>
```

### workspace.yaml

每个虚拟项目根目录下自动生成 `workspace.yaml`，声明式描述项目信息和子仓列表，供后续命令读取使用。详见 `references/workspace-yaml-schema.md`。

## 触发词

`vp-init`、`vp-sync`、`vp-commit`、`vp-push`、`vp-deploy`、初始化虚拟项目、创建聚合工作区、多仓软连、刷新workspace、添加仓库、移除仓库、批量提交、批量推送、部署测试。

## 使用示例

### 初始化虚拟项目

```
vp-init member-harmony
源仓:
  git@git.dz11.com:wsd/ms/member/common-biz-java.git @ feature/harmony
  git@git.dz11.com:wsd/ms/member/member-center-app-java.git @ feature/harmony
--live live
--purpose "会员体系统一改造"
```

### 添加仓库

```
vp-sync git@git.dz11.com:wsd/ms/member/membercore-srv-java.git @ feature/harmony
```

### 批量提交并推送

```
vp-commit "feat: 统一会员等级字段"
vp-push
```

### 部署到测试环境

```
vp-deploy
```

## 注意事项

- 仅支持 `git.dz11.com` 域名下的仓库
- 所有操作（commit/push/deploy）需要用户确认后执行
- `vp-deploy` 串行执行，失败即停
- 禁止 `git push --force`
- 禁止修改主仓库当前分支
