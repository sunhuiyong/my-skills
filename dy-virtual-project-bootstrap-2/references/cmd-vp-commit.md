# vp-commit — 批量提交

## 触发词

批量提交、全部提交、vp-commit

## 输入

| 参数 | 必填 | 说明 |
|------|------|------|
| commit message | 是 | 统一提交消息；未提供则追问 |
| `--exclude <name>` | 否 | 排除指定子仓 |

## 前置条件

- 当前在虚拟项目目录下（或可定位到）
- workspace.yaml 存在

## 执行步骤

```
步骤 1: 读取 workspace.yaml → repos 列表
步骤 2: 逐仓检测变更
        for repo in repos:
            path = "<虚拟项目>/$repo.path"
            changes=$(git -C "$path" status --porcelain)
            if [ -n "$changes" ]; then
                count=$(echo "$changes" | wc -l)
                modified=$(echo "$changes" | grep -c '^ M\|^M ')
                added=$(echo "$changes" | grep -c '^??')
                # 记录: {name, count, modified, added}
            fi
步骤 3: 展示预览表格
        ┌────────────────────────┬──────────┬──────────────────┐
        │ 子仓                   │ 变更文件 │ 状态概要          │
        ├────────────────────────┼──────────┼──────────────────┤
        │ common-biz-java        │ 5        │ 3 modified, 2 new│
        │ member-center-app-java │ 2        │ 2 modified       │
        │ membercore-srv-java    │ 0        │ ⏭️ 无变更，跳过   │
        └────────────────────────┴──────────┴──────────────────┘
        
        ⚠️ 等待用户确认（可修改 message / 排除子仓）
        
步骤 4: 用户确认后，逐仓提交
        for repo in changed_repos:
            cd "$repo_path"
            git add -A
            git commit -m "$MESSAGE"
            # 记录 commit SHA 或失败原因
        
步骤 5: 输出结果表
        ┌────────────────────────┬────────┬───────────┐
        │ 子仓                   │ 结果   │ SHA       │
        ├────────────────────────┼────────┼───────────┤
        │ common-biz-java        │ ✅ 成功 │ a1b2c3d  │
        │ member-center-app-java │ ✅ 成功 │ e4f5g6h  │
        │ membercore-srv-java    │ ⏭️ 跳过 │ -        │
        └────────────────────────┴────────┴───────────┘
```

## 错误处理

| 错误 | 动作 |
|------|------|
| pre-commit hook 拒绝 | 记录失败原因，继续下一个子仓 |
| 无变更子仓 | 自动跳过 |
| workspace.yaml 不存在 | 停止，提示先 vp-init |

## 安全约束

- **禁止未确认直接提交**
- 用户可为每个子仓指定不同 message
