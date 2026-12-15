# AGENTS.md 模板

虚拟项目根目录下 `AGENTS.md` 的标准骨架。

## 模板

```markdown
# AGENTS

## 工作区边界
- 这里不是单一 Git 仓库，而是 N 个独立子仓的聚合目录：`子仓1/`、`子仓2/`、...
- 各子目录是 git worktree 或软链接；在子目录里执行 `git` 会正常工作。
- worktree 子目录的 `.git` 是一个文件（非目录），指向主仓库的 `.git/worktrees/`。
- 不要在根目录执行 `git`、Maven、npm 或大范围代码搜索；先进入目标子仓。
- `.opencode/`、`openspec/`、`raw/`、`reports/` 是工作目录，不是业务代码。
- `workspace.yaml` 是虚拟项目的声明式描述文件，包含所有子仓配置和项目元信息。

## 项目信息
- 项目名：<name>
- 用途：<purpose>
- 创建时间：<created_at>

## 伏羲信息
- 不能在根目录维护统一的伏羲应用信息；到具体子仓查。

## 子仓信息
| 子目录 | 模式 | 开发分支 | 测试分支 | 主仓库路径 |
|--------|------|----------|----------|-----------|
| common-biz-java | worktree | feature/xxx | live | $HOME/Project/git.dz11.com/... |
| membercore-srv-java | symlink | (同主仓) | - | $HOME/Project/git.dz11.com/... |

## vp 命令速查
- `vp-sync`：刷新 workspace.yaml
- `vp-update`：添加/移除仓库
- `vp-commit`：批量提交所有变更子仓
- `vp-push`：推送所有子仓到远程
- `vp-deploy`：合并开发分支到测试分支并推送

## 容易猜错的名字
- （按实际情况填写）
```

## 生成规则

- 子仓有自己 `AGENTS.md` 的只写一句"进入后先读子仓说明"
- 子仓没有 `AGENTS.md` 的可在根文件保留最小速记（模块、启动类、验证命令）
- 不写业务细节、文档链接、未核实信息
- 已有根 `AGENTS.md` 时增量更新，不盲目重写
- `<name>`、`<purpose>`、`<created_at>` 从 `workspace.yaml` 读取
- 子仓表格从 `workspace.yaml` 的 `repos` 列表生成
