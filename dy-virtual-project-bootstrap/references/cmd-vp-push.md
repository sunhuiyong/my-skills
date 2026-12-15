# vp-push — 推送到远程

## 触发词

批量推送、全部推送、vp-push

## 输入

| 参数 | 必填 | 说明 |
|------|------|------|
| `--exclude <name>` | 否 | 排除指定子仓 |

## 前置条件

- workspace.yaml 存在
- 各子仓有 upstream tracking

## 执行步骤

```
步骤 1: 读取 workspace.yaml → repos 列表
步骤 2: 逐仓检测未推送提交
        for repo in repos:
            path = "<虚拟项目>/$repo.path"
            branch=$(git -C "$path" symbolic-ref --short HEAD)
            ahead=$(git -C "$path" rev-list --count @{upstream}..HEAD 2>/dev/null || echo "0")
            if [ "$ahead" -gt 0 ]; then
                # 记录: {name, branch, ahead}
            fi
步骤 3: 展示预览表格
        ┌────────────────────────┬──────────────────┬──────────────┐
        │ 子仓                   │ 分支             │ 未推送提交数  │
        ├────────────────────────┼──────────────────┼──────────────┤
        │ common-biz-java        │ feature/xxx      │ 3            │
        │ member-center-app-java │ feature/xxx      │ 1            │
        │ membercore-srv-java    │ master           │ ⏭️ 已同步     │
        └────────────────────────┴──────────────────┴──────────────┘
        
        ⚠️ 等待用户确认
        
步骤 4: 逐仓推送
        for repo in push_repos:
            cd "$repo_path"
            git push origin "$branch"
            # 记录成功或失败原因
        
步骤 5: 输出结果表
        ┌────────────────────────┬──────────────────┬────────────────────┐
        │ 子仓                   │ 分支             │ 结果                │
        ├────────────────────────┼──────────────────┼────────────────────┤
        │ common-biz-java        │ feature/xxx      │ ✅ 推送成功         │
        │ member-center-app-java │ feature/xxx      │ ❌ 被拒绝（需 pull）│
        └────────────────────────┴──────────────────┴────────────────────┘
```

## 错误处理

| 错误 | 动作 |
|------|------|
| 远程有新提交（reject） | 记录失败，提示用户手动 pull，继续下一个 |
| 无 upstream | 使用 `git push -u origin $branch` 首次设置 |
| 网络错误 | 记录失败原因，继续下一个 |

## 安全约束

- **禁止 `--force` 推送**
- **禁止未确认直接推送**
- 推送失败不影响其他子仓
