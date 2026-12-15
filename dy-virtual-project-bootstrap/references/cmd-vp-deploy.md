# vp-deploy — 合并到测试分支并推送

## 触发词

部署测试、合并到live、deploy、vp-deploy

## 输入

| 参数 | 必填 | 说明 |
|------|------|------|
| `--exclude <name>` | 否 | 排除指定子仓 |

## 前置条件

- workspace.yaml 存在
- 子仓配置了 `live` 字段（未配置的自动跳过）
- 所有相关子仓**无未提交修改**

## 执行步骤

```
步骤 1: 读取 workspace.yaml，筛选 repos[].live 非空的子仓
步骤 2: 预检查（逐仓）
        for repo in deploy_repos:
            # 工作区必须干净
            dirty=$(git -C "$path" status --porcelain)
            if [ -n "$dirty" ]; then
                ❌ 停止: "$name 有未提交修改，请先 vp-commit"
            fi
            # 建议先推送
            ahead=$(git -C "$path" rev-list --count @{upstream}..HEAD 2>/dev/null)
            if [ "$ahead" -gt 0 ]; then
                ⚠️ WARNING: "$name 有 $ahead 个未推送提交，建议先 vp-push"
            fi
步骤 3: 展示部署计划
        ┌────────────────────────┬──────────────────┬──────────┬────────────┐
        │ 子仓                   │ 开发分支         │ 测试分支  │ 操作       │
        ├────────────────────────┼──────────────────┼──────────┼────────────┤
        │ common-biz-java        │ feature/xxx      │ live     │ merge→push │
        │ member-center-app-java │ feature/xxx      │ live     │ merge→push │
        │ membercore-srv-java    │ -                │ -        │ ⏭️ 跳过     │
        └────────────────────────┴──────────────────┴──────────┴────────────┘
        
        🚨 这是破坏性操作（修改远程测试分支），等待用户明确确认
        
步骤 4: 逐仓串行执行（任一失败立即停止后续）
        for repo in deploy_repos:
            cd "$repo_path"
            DEV="$repo.branch"
            LIVE="$repo.live"
            
            # 4a. Fetch
            git fetch origin
            
            # 4b. 切到测试分支
            git checkout "$LIVE" 2>/dev/null || git checkout -b "$LIVE" "origin/$LIVE"
            
            # 4c. 拉取最新
            git pull origin "$LIVE"
            
            # 4d. 合并开发分支
            git merge "$DEV" --no-ff -m "merge $DEV into $LIVE"
            # 冲突 → git merge --abort && git checkout "$DEV" → ❌ 停止
            
            # 4e. 推送
            git push origin "$LIVE"
            # 失败 → git checkout "$DEV" → ❌ 停止
            
            # 4f. 切回开发分支
            git checkout "$DEV"
        
步骤 5: 输出结果表
        ┌────────────────────────┬──────────────────────────┬────────┬──────────────────┐
        │ 子仓                   │ 操作                     │ 结果   │ 备注              │
        ├────────────────────────┼──────────────────────────┼────────┼──────────────────┤
        │ common-biz-java        │ merge feature/xxx → live │ ✅ 成功│ pushed           │
        │ member-center-app-java │ merge feature/xxx → live │ ❌ 冲突│ abort, 切回dev   │
        └────────────────────────┴──────────────────────────┴────────┴──────────────────┘
```

## 异常处理

| 异常 | 恢复动作 | 后续 |
|------|----------|------|
| 合并冲突 | `git merge --abort` + `git checkout $DEV` | 停止所有后续子仓 |
| 推送失败 | `git checkout $DEV` | 停止所有后续子仓 |
| checkout 失败 | 报告错误 | 停止所有后续子仓 |

**恢复保证**：无论何种失败，当前子仓**必须**切回开发分支。

## 安全约束

- **禁止跳过用户确认**
- **禁止并行执行**（串行，失败即停）
- **禁止 force push**
- 合并必须用 `--no-ff`
