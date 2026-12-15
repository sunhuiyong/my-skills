## 接口名称
> 接口辅助描述
- 请求方式：`GET/POST/PUT/DELETE`
- Content-Type: `application/json `[POST/PUT请求特有]
- Web接口地址：`/wgapi/your/endpoint` [Web接口特有]
- APP接口地址：`/mgapi/your/endpoint` [APP接口特有]
- 通用接口地址：`/api/your/endpoint` [若无前缀则为通用接口]
- 是否需要登录：`是/否`
- 是否分页：`是/否` [若没有分页参数，则无此项]
- 是否缓存：`是/否`
- csrf校验：`是/否` [Web接口特有]
- 对接人：@commit作者

**请求参数** 

| 参数名 | 类型 | 必须 | 说明 |
|--------|------|------|------|
| rid | 整形(uint32) | 否 | 房间ID，默认为0 |

**请求示例**

```
curl -X GET "http://api.example.com/api/your/endpoint?rid=123" \
-H "accept: application/json"
```

**响应参数**

```
{
    "error": 0, // 状态码，0表示成功，非0表示失败
    "msg": "请求正常", // 状态描述信息
    "data": { // 数据对象
        "total": 10, // 总数
        "list": [ // 列表
            {
                "rid": 123456, // 房间ID
                ... // 其他字段
            }
        ]
    }
}
```

---