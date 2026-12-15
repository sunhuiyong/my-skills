# vp-sync — 同步子仓库（刷新/添加/移除）

## 触发词

添加仓库、移除仓库、刷新workspace、同步workspace、vp-sync

## 三种模式

| 调用方式 | 行为 |
|----------|------|
| `/vp-sync`（无参数） | 扫描磁盘状态，刷新 workspace.yaml |
| `/vp-sync <repo> @ branch` | 添加仓库到虚拟项目 |
| `/vp-sync --remove <name>` | 从虚拟项目移除仓库 |

---

## 模式 1：刷新（无参数）

从虚拟项目的实际磁盘状态重新生成 `workspace.yaml`。

### 执行步骤

```
步骤 1: 定位虚拟项目目录
        - cwd 在 $HOME/Project/virtual-business/<name>/ 下 → 使用该项目
        - 否则 → 追问用户指定项目名
步骤 2: 扫描一级子目录（排除 openspec/ raw/ reports/ .opencode/ .idea/）
步骤 3: 逐目录判断类型
        - symlink → readlink 获取主仓路径，mode=symlink
        - .git 文件存在 → worktree，git rev-parse --git-common-dir 获取主仓
        - .git 目录存在 → ⚠️ 异常，告知用户不应存在独立仓库
        - 其他 → 跳过
步骤 4: 收集每个子仓信息
        branch=$(git -C "$path" symbolic-ref --short HEAD 2>/dev/null || echo "DETACHED")
        remote=$(git -C "$path" remote get-url origin 2>/dev/null || echo "")
步骤 5: 读取旧 workspace.yaml，保留用户手动字段：
        - purpose
        - repos[].live
        - repos[].codegraph
        - artifacts（自定义目录）
步骤 6: 按 Schema 生成新 workspace.yaml，updated_at = 当天
步骤 7: 输出变更摘要（新增/移除/分支变化的子仓）
```

---

## 模式 2：添加仓库

### 输入

- 源仓地址（本地路径 / HTTPS / SSH）
- 可选：`@ <branch>`
- 可选：`--live <branch>`

### 执行步骤

```
步骤 1: 读取 workspace.yaml，确认虚拟项目存在
步骤 2: 解析源仓地址 → 本地路径（同 vp-init 步骤 5）
步骤 3: 检查子仓名（basename）是否已存在 → 存在则 ❌ 停止
步骤 4: 若主仓不存在 → git clone（同 vp-init 步骤 6）
步骤 5: 创建 worktree/symlink（同 vp-init 步骤 8）
步骤 6: 在 workspace.yaml 的 repos 列表追加新条目
步骤 7: 更新 AGENTS.md 子仓表格
步骤 8: updated_at = 当天
```

### 输出

- 新增子仓信息（名称、模式、分支）
- workspace.yaml 已更新

---

## 模式 3：移除仓库

### 输入

- `--remove <子仓名>` 或 `-r <子仓名>`

### 执行步骤

```
步骤 1: 读取 workspace.yaml，确认子仓名存在
步骤 2: 检查未提交修改
        dirty=$(git -C "$sub_path" status --porcelain)
        - 有修改 → ❌ 停止，提示用户先处理
步骤 3: 移除子目录
        - worktree:
          MAIN_REPO=$(git -C "$sub_path" rev-parse --path-format=absolute --git-common-dir | sed 's|/.git$||')
          git -C "$MAIN_REPO" worktree remove "$sub_path"
        - symlink:
          rm "$sub_path"
步骤 4: 从 workspace.yaml 移除该条目
步骤 5: 更新 AGENTS.md
步骤 6: updated_at = 当天
```

### 输出

- 已移除的子仓信息
- workspace.yaml 已更新
