---
name: dy-doc-api
description: 使用AI助手生成API接口文档的规范，支持Go、Java、Python、Node.js等多种语言，确保文档清晰和一致性。
---

# API接口文档规范

## 接口模板样例
参考模板[demo doc](references/doc-demo.md)

## Step1 明确需要生成文档的接口范围
确定需要生成文档的接口范围，要求开发者提供接口名，或者提供代码路径。

## Step2 识别编程语言
根据代码文件后缀或内容，判断当前接口使用的编程语言，后续各步骤按对应语言规范执行：

| 语言 | 文件后缀 | 常见Web框架 |
|------|----------|------------|
| Go | `.go` | Echo、Gin、net/http |
| Java | `.java` | Spring Boot/MVC、JAX-RS |
| Python | `.py` | FastAPI、Flask、Django |
| Node.js/TypeScript | `.ts` / `.js` | Express、Koa、Fastify、NestJS |

## Step3 先找到接口入口
在代码库中找到接口的路由注册或控制器声明，不同语言的典型位置如下：

**Go（Echo / Gin）**
```go
// Echo
e.GET("/mgapi/your/endpoint", s.YourEndpointHandler)
// Gin
r.GET("/mgapi/your/endpoint", s.YourEndpointHandler)
```
斗鱼GO语言服务通常`/mgapi/`为APP接口，`/wgapi/`为Web接口。若没有类似前缀，则为通用接口。

**Java（Spring Boot）**
```java
@RestController
@RequestMapping("/api/your")
public class YourController {
    @GetMapping("/endpoint")
    public ResponseEntity<YourResponse> yourEndpoint(...) { ... }
}
```

**Python（FastAPI）**
```python
@app.get("/api/your/endpoint")
async def your_endpoint(...):
    ...
```

**Python（Flask）**
```python
@bp.route("/api/your/endpoint", methods=["GET"])
def your_endpoint():
    ...
```

**Node.js/TypeScript（Express / NestJS）**
```typescript
// Express
router.get('/api/your/endpoint', yourHandler);
// NestJS
@Get('/endpoint')
yourEndpoint(...) { ... }
```

## Step4 梳理接口请求参数
根据入口函数读取请求参数的方式，列出所有参数及其类型：

**Go**
```go
type YourRequest struct {
    Rid uint32 `form:"rid" json:"rid"` // 房间ID
}
```

**Java（Spring Boot）**
```java
// Query 参数
@RequestParam(value = "rid", required = false, defaultValue = "0") Long rid
// Body 参数
@RequestBody YourRequest request

public class YourRequest {
    @JsonProperty("rid")
    private Long rid; // 房间ID
}
```

**Python（FastAPI）**
```python
class YourRequest(BaseModel):
    rid: int = Field(0, description="房间ID")

# Query 参数直接声明在函数签名中
async def your_endpoint(rid: int = Query(0, description="房间ID")):
    ...
```

**Python（Flask）**
```python
rid = request.args.get("rid", 0, type=int)  # 房间ID
```

**Node.js/TypeScript（Express）**
```typescript
const rid = req.query.rid as string; // 房间ID
// 或 Body
interface YourRequest { rid: number; }
const body: YourRequest = req.body;
```

## Step5 梳理接口响应参数
必须将字段注释一并梳理到响应参数说明中：

**Go**
```go
type YourResponse struct {
    Total int        `json:"total"` // 总数
    List  []YourItem `json:"list"`  // 列表
}
type YourItem struct {
    Rid int64 `json:"rid"` // 房间ID
}
```

**Java（Spring Boot）**
```java
public class YourResponse {
    /** 总数 */
    private Integer total;
    /** 列表 */
    private List<YourItem> list;
}
public class YourItem {
    /** 房间ID */
    private Long rid;
}
```

**Python（FastAPI）**
```python
class YourItem(BaseModel):
    rid: int  # 房间ID

class YourResponse(BaseModel):
    total: int  # 总数
    list: List[YourItem]  # 列表
```

**Node.js/TypeScript**
```typescript
interface YourItem { rid: number; }  // 房间ID
interface YourResponse {
    total: number;  // 总数
    list: YourItem[];  // 列表
}
```

## Step6 梳理接口基础信息
根据接口代码，梳理接口的基础信息，包括请求方式、Content-Type、是否需要登录、是否分页、是否缓存、csrf校验等。

- 若接口使用`/wgapi/`前缀（Go服务），则为Web接口，且需要csrf校验。
- 若接口使用`/mgapi/`前缀（Go服务），则为APP接口，不需要csrf校验。
- 若接口无上述前缀，则为通用接口，仅显示通用接口地址字段。
- 若接口无分页，则不显示分页字段。
- Java/Python/Node.js 服务通常无`/wgapi/`、`/mgapi/`区分，均作为通用接口处理。

## Step7 编写接口描述
根据接口注释、梳理的请求参数、响应参数和状态码，编写接口描述文档。

## Step8 补全对接人
必须使用脚本，不允许直接使用git命令查找选中接口的行的最近提交记录，补全对接人信息。

使用 `scripts/anchor.sh` 脚本获取接口定义行的作者信息：
```bash
# 使用方法
bash skills/dy-doc-go-api/scripts/anchor.sh <文件路径> <行号>

# 示例：查找 router.go 文件第 100 行的作者（Go）
bash skills/dy-doc-go-api/scripts/anchor.sh router.go 100

# 示例：查找 YourController.java 文件第 25 行的作者（Java）
bash skills/dy-doc-go-api/scripts/anchor.sh YourController.java 25

# 示例：查找 your_router.py 文件第 30 行的作者（Python）
bash skills/dy-doc-go-api/scripts/anchor.sh your_router.py 30
```

脚本会自动提取该行最近一次提交的作者名称，将其作为对接人填写到文档中。

## Step9 编写请求的curl示例
```markdown
**请求示例**
```bash
curl -X POST "http://api.example.com/api/your/endpoint?rid=123" \
-H "Content-Type: application/json" \
-d '{"rid":123}'
```

## Step10 校准markdown格式
确保生成的markdown文档符合规范，注意以下几点：
注意markdown标记不要添加语言标记，例如直接按照模板样例编写（正例）：
```
...
```

不要添加语言标记（反例）：
```json
```

## Step11 校准换行
严格按照模板样例的换行格式编写，不允许多的换行。

## Step12 完成接口文档编写
在项目根目录创建临时markdown文件，将上述内容整合成完整的接口文档，确保格式一致，内容清晰。


---

**版本：** 2.0.0
**最后更新：** 2026-03-24
**维护者：** 李科笠