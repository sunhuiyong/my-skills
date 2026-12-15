---
name: dy-virtual-project-bootstrap
description: 虚拟项目全生命周期管理：初始化(vp-init)、同步仓库(vp-sync)、批量提交(vp-commit)、推送远程(vp-push)、合并部署(vp-deploy)。把多个 git.dz11.com 仓库聚合到 $HOME/Project/virtual-business 下，支持 worktree（默认）和 symlink 模式。触发词：vp-init、vp-sync、vp-commit、vp-push、vp-deploy、初始化虚拟项目、创建聚合工作区、多仓软连、刷新workspace、添加仓库、移除仓库、批量提交、批量推送、部署测试。
metadata:
  author: taiyi
  version: "5.0"
---

# 虚拟项目全生命周期管理

在 `$HOME/Project/virtual-business/<project-name>` 下创建、管理、部署多仓聚合工作区。

---

## 命令路由

收到用户请求后，匹配命令 → 读取对应 `references/cmd-*.md` → 按步骤执行。

| 命令 | 参考文件 | 触发词 |
|------|----------|--------|
| **vp-init** | `references/cmd-vp-init.md` | 初始化虚拟项目、创建聚合工作区 |
| **vp-sync** | `references/cmd-vp-sync.md` | 添加仓库、移除仓库、刷新workspace、同步workspace |
| **vp-commit** | `references/cmd-vp-commit.md` | 批量提交、全部提交 |
| **vp-push** | `references/cmd-vp-push.md` | 批量推送、全部推送 |
| **vp-deploy** | `references/cmd-vp-deploy.md` | 部署测试、合并到live、deploy |

辅助参考：

| 文件 | 内容 |
|------|------|
| `references/workspace-yaml-schema.md` | workspace.yaml Schema、字段详解、示例 |
| `references/agents-md-template.md` | AGENTS.md 骨架模板和生成规则 |
| `references/vp-init-worktree-steps.md` | worktree 创建的详细 git 命令 |

---

## 硬规则（所有命令共享）

### 固定根目录

```
虚拟项目: $HOME/Project/virtual-business
真实仓库: $HOME/Project/git.dz11.com
```

### 模式

| 模式 | 默认 | 本质 | 退化条件 |
|------|------|------|----------|
| **worktree** | 是 | git worktree | - |
| symlink | 否 | 软链接 | 目标分支 = 主仓当前分支时自动退化 |

### 远程地址映射

仅 `git.dz11.com`：去协议/主机/`.git` → `$HOME/Project/git.dz11.com/<path>`。非该域名 → **停止**。

### 源仓输入格式

```
本地: $HOME/Project/git.dz11.com/wsd/ms/member/common-biz-java
HTTPS: https://git.dz11.com/growth_rd/server/foo
SSH:   git@git.dz11.com:growth_rd/server/foo.git
分支:  <地址> @ <branch>
```

默认分支：`git symbolic-ref refs/remotes/origin/HEAD` → 回退 `master`

---

## 冲突处理

| 情况 | 动作 |
|------|------|
| 目标分支 = 主仓当前分支 | 退化 symlink |
| 分支已被其他 worktree 占用 | 停止 |
| 已有正确 worktree/symlink | 跳过（幂等） |
| worktree 分支不匹配 / symlink 指向错误 | 停止 |
| 非 git 仓库 / origin 不一致 | 停止 |
| 分支本地+远程都不存在 | 停止，询问是否新建 |
| AGENTS.md 已存在 | 增量更新 |

所有**停止**必须告知用户原因，不静默跳过。

---

## 禁止事项

- 禁止 clone 到虚拟项目目录或 `git.dz11.com` 之外
- 禁止在根目录执行全量构建或大范围代码搜索
- 禁止 `git push --force`
- 禁止跳过用户确认（vp-commit / vp-push / vp-deploy）
- 禁止 vp-deploy 并行执行（串行，失败即停）
- 禁止修改主仓库当前分支
- 禁止复述敏感信息
