# AI 看点：Redis Cluster Key 与反馈核验统计收口

## 1. Redis Key 模板记法

设计文档中必须把“变量占位符”和“Redis Cluster Hash Tag 的字面花括号”区分开：

- `<...>`：变量占位符，实际 Key 中替换为具体值；
- `{...}`：Redis Cluster Hash Tag 的字面花括号，实际 Key 中必须保留。

推荐写法：

```text
分享总数：              ai:hs:{<highlight_id>}
UID 24 小时分享标记：   ai:hs:{<highlight_id>}:uid:<uid>
```

实际示例：

```text
highlight_id=12345, uid=67890
ai:hs:{12345}
ai:hs:{12345}:uid:67890
```

两个 Key 都以 `{12345}` 计算 Slot，因此同一看点的数据位于同一 Redis Cluster Slot。写入飞书 XML 时，展示用尖括号必须转义为 `&lt;highlight_id&gt;`、`&lt;uid&gt;`，避免被当成 XML 标签。

## 2. 24 小时分享限制

- 分享总数 Key 不设 TTL；
- UID 分享标记使用 String，`SET key 1 NX EX 86400`；
- 标记与计数必须通过同 Slot Lua 原子更新；
- 重复请求不刷新 TTL；
- Redis 写入失败时不返回分享成功；
- 若业务要求硬限制，必须避免 UID 标记被内存淘汰，否则只能提供尽力而为语义。

## 3. 用户反馈核验统计

`ai_highlight_correction_user_feedback_stat` 不再保存“反馈总数 / 核验通过数”，而是按最终核验分类分别累计：

```sql
`feedback_valid_count` int(10) unsigned NOT NULL DEFAULT '0' COMMENT '核验结果为有效的反馈数',
`feedback_interference_count` int(10) unsigned NOT NULL DEFAULT '0' COMMENT '核验结果为干扰的反馈数',
`feedback_neutral_count` int(10) unsigned NOT NULL DEFAULT '0' COMMENT '核验结果为中性的反馈数'
```

需要总数时由三类计数相加得到，不额外保存冗余 `feedback_total_count`。表名可保持不变，但表注释和文档标题应使用“用户反馈核验结果统计”，不要继续写“通过率统计”。
