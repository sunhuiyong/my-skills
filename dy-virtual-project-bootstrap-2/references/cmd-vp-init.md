# vp-init — 初始化虚拟项目

## 触发词

初始化虚拟项目、创建聚合工作区、vp-init

## 输入

| 参数 | 必填 | 说明 |
|------|------|------|
| 虚拟项目名 | 是 | 目录名；未提供则从源仓路径推断或追问 |
| 源仓列表 | 是 | 每行一个（本地路径 / HTTPS / SSH），可追加 `@ <branch>` |
| `--live <branch>` | 否 | 指定测试环境分支（写入 workspace.yaml） |
| `--purpose "<desc>"` | 否 | 项目描述 |

## 执行步骤

```
步骤 1: echo $HOME → 记为 HOME_DIR
步骤 2: 校验 $HOME/Project/virtual-business 和 $HOME/Project/git.dz11.com 存在
步骤 3: 目标目录 = $HOME/Project/virtual-business/<project-name>
步骤 4: 冲突检查
        - 不存在 → mkdir -p
        - 含 workspace.yaml/AGENTS.md/.opencode/openspec/raw → 增量更新
        - 其他非空 → ❌ 停止
步骤 5: 逐条解析源仓，远程地址映射为本地路径，提取 @ <branch>
步骤 6: 对不存在的主仓执行 git clone（仅 clone 到 git.dz11.com/）
        - clone 失败 → ❌ 停止
步骤 7: 校验全部主仓库路径是 Git 仓库且 origin 一致
步骤 8: 创建 Worktree/Symlink → 详见 vp-init-worktree-steps.md
步骤 9: mkdir -p openspec/ raw/ reports/
步骤 10: 验证
         - worktree: git -C <path> rev-parse --is-inside-work-tree
         - symlink: readlink <path>
         - git worktree list（确认无 prunable）
步骤 11: 生成 workspace.yaml → Schema 见 workspace-yaml-schema.md
步骤 12: 生成/更新 AGENTS.md → 模板见 agents-md-template.md
```

## Symlink 模式

当用户显式指定 `模式: symlink` 时：步骤 1-7 同上，步骤 8 改为 `ln -s`（指向正确跳过，指向错误停止），步骤 9-12 不变。

## 输出要求

完成后**必须**列出：
- 虚拟项目绝对路径
- 模式（worktree / symlink / 混合）
- 新 clone 的仓库 / 复用的仓库
- 子仓状态表（子目录、模式、分支、说明）
- workspace.yaml 状态（新建/更新）
- AGENTS.md 状态（新建/更新/未变）
- 冲突或异常（若有）

## 错误处理

| 错误 | 动作 |
|------|------|
| 根目录不存在 | 停止，告知用户 |
| clone 失败 | 停止，显示 git 错误 |
| origin 不一致 | 停止，显示实际 vs 期望 |
| 非 git.dz11.com 地址 | 停止，告知不支持 |
| 分支不存在（本地+远程） | 停止，询问是否新建 |
