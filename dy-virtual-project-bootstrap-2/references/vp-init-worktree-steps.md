# vp-init Worktree 创建详细步骤

## 步骤 8：创建 Worktree（核心步骤）

对每个源仓执行以下逻辑：

```bash
MAIN_REPO="<主仓库绝对路径>"
WORKTREE_PATH="<虚拟项目目录>/<basename>"
TARGET_BRANCH="<用户指定的分支或默认分支>"
```

### 8a：Fetch 最新远程

```bash
cd "$MAIN_REPO"
git fetch origin
```

### 8b：检查分支冲突

```bash
CURRENT_BRANCH=$(git -C "$MAIN_REPO" symbolic-ref --short HEAD 2>/dev/null)
```

- `TARGET_BRANCH == CURRENT_BRANCH` → **退化为 symlink**：
  ```bash
  ln -s "$MAIN_REPO" "$WORKTREE_PATH"
  ```

- 目标分支已被其他 worktree 占用（`git worktree list` 检查）→ **停止**

### 8c：创建 Worktree

```bash
# 检查本地分支是否存在
git -C "$MAIN_REPO" rev-parse --verify "$TARGET_BRANCH" 2>/dev/null
```

- 本地分支存在：
  ```bash
  git -C "$MAIN_REPO" worktree add "$WORKTREE_PATH" "$TARGET_BRANCH"
  ```

- 本地不存在但远程存在（`origin/$TARGET_BRANCH`）：
  ```bash
  git -C "$MAIN_REPO" worktree add -b "$TARGET_BRANCH" "$WORKTREE_PATH" "origin/$TARGET_BRANCH"
  ```

- 本地和远程都不存在 → **停止**，询问是否新建

### 8d：幂等检查

`WORKTREE_PATH` 已存在时：
- 有效 worktree 且分支匹配 → 跳过
- 有效 worktree 但分支不匹配 → **停止**
- symlink 且指向正确主仓 → 跳过
- 其他 → **停止**

---

## 收集子仓信息（用于生成 workspace.yaml）

```bash
BRANCH=$(git -C "$WORKTREE_PATH" symbolic-ref --short HEAD)
REMOTE=$(git -C "$WORKTREE_PATH" remote get-url origin)
MAIN_REPO_REL=<相对于 $HOME/Project/git.dz11.com 的路径>
```
