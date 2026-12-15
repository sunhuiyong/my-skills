# 短信验证码服务（CaptchaRpc）

## 概述

短信验证码服务通过会员中台 `CaptchaRpc` 接口发送和校验验证码，内置 IP/UID 频率限制和防刷策略。

**接口文档**：[会员中台短信认证](https://doc.douyu.tv/ddse/preview/space/115507?sid=218&pid=61647)

> **⚠️ 权限申请**：调用此接口前需先在会员中台申请接口请求权限（HTTP 和 Dubbo 调用均需申请）

> **🛡️ 防刷策略提示**：会员中台已内置以下防刷限制（按天统计错误提交次数）：
> - **手机号维度**：最多 10 次/天
> - **UID 维度**：最多 40 次/天
> - **IP 维度**：最多 200 次/天
> - **发送间隔**：两次发送间隔 < 60 秒时抛出异常

## 服务地址

| 环境 | 地址 |
|------|------|
| 线下 | `http://wsd-member-common-biz-java.live.dz11.com` |
| 线上 | `http://wsd-member-common-biz-java-bj-g.prod.ali.oyw` |

---

## Go 语言实现

### 配置

> **配置文件定位：** 在项目中搜索 `*.toml` 或 `minerva.resty` 关键字，定位现有配置文件（通常为`config/*.toml`）

在配置文件中添加：

```toml
[minerva.resty.memberBiz]
    addr = "http://wsd-member-common-biz-java.live.dz11.com"   # 线下
    # addr = "http://wsd-member-common-biz-java-bj-g.prod.ali.oyw"  # 线上
    timeout = "3s"
    appName = "your-app-name"   # 应用名称（在会员中台申请）
    secret = "your-app-secret"  # 应用密钥（在会员中台申请）
```

**配置说明：**
- `appName`：应用名称，需在会员中台申请接口权限时获取
- `secret`：应用密钥，用于签名校验，需在会员中台申请

### 初始化

> **路径自动识别：** 
> 1. 在当前项目中搜索 `resty.StdNew` 或 `resty.Invoker`，定位现有 resty 客户端目录（通常为 `internal/pkg/resty/`）
> 2. 在该目录下新建 `memberbiz/` 子目录，创建 `init.go` 实现初始化
> 3. 若项目中无现有 resty 客户端，可参考 `internal/pkg/resty/` 或 `internal/pkg/hrpc/` 等目录结构新建

```go
package memberbiz

import (
    "context"
    "fmt"
    "net/http"
    "time"

    "git.dz11.com/vega/minerva/cfg"
    "git.dz11.com/vega/minerva/client/resty"
    "git.dz11.com/vega/minerva/log"
)

type Instance struct {
    *resty.Client
    appName string
    secret  string
}

func NewInstance() *Instance {
    return &Instance{
        Client:  resty.StdNew("memberBiz"),
        appName: cfg.GetString("minerva.resty.memberBiz.appName"),
        secret:  cfg.GetString("minerva.resty.memberBiz.secret"),
    }
}

// PhoneCaptchaReq 短信验证码请求
type PhoneCaptchaReq struct {
    CachePre        string     `json:"cachePre"`        // 缓存前缀（业务标识）
    Phone           string     `json:"phone"`           // 手机号（可选，与 UseBindPhone 二选一）
    AreaCode        string     `json:"areaCode"`        // 手机区号（如 86）
    Uid             uint32     `json:"uid"`             // 用户 UID
    Ip              string     `json:"ip"`              // 用户 IP（用于防刷限制）
    LimitUid        uint32     `json:"limitUid"`        // 0=全部限制 1=只限制成功 2=只限制失败 3=不限制
    UseBindPhone    bool       `json:"useBindPhone"`    // true=使用用户绑定手机号
    Tid             uint32     `json:"tid"`             // 短信模板 ID（可选）
    TVals           []string   `json:"tVals"`           // 模板变量值
    PhoneCaptcha    string     `json:"phoneCaptcha"`    // 验证码（校验时填写）
    McBizClientInfo ClientInfo `json:"mcBizClientInfo"` // 客户端信息
}

// ClientInfo 客户端信息
type ClientInfo struct {
    TimeStamp  int64  `json:"timeStamp"`   // 时间戳（毫秒）
    AppName    string `json:"appName"`     // 应用名称
    IP         string `json:"ip"`          // 用户 IP
    Sign       string `json:"sign"`        // 签名（MD5）
    RequestURI string `json:"request_uri"` // 请求标识
    TraceID    string `json:"traceId"`     // 链路追踪 ID
}

// ReqTemplate JSON-RPC 请求模板
type ReqTemplate struct {
    Jsonrpc string      `json:"jsonrpc"`
    Method  string      `json:"method"`
    Params  interface{} `json:"params"`
    Id      uint32      `json:"id"`
}

// ResTemplate JSON-RPC 响应模板
type ResTemplate struct {
    Jsonrpc string         `json:"jsonrpc"`
    Result  *McBizResultVo `json:"result"`
    Id      uint32         `json:"id"`
}

// McBizResultVo 会员中台响应
type McBizResultVo struct {
    Error int    `json:"error"` // 错误码，20000=成功
    Msg   string `json:"msg"`   // 错误信息
    Data  bool   `json:"data"`  // 返回数据
}
```

> **注意**：以上所有类型和方法均属于同一个 `package memberbiz` 文件，生成代码时**不要重复声明 `package`**。以下方法也属于同一个包，直接追加到文件中即可。

### 依赖注入

> **检测项目依赖注入方式：** 搜索项目中是否存在 `wire.go` 或 `wire_gen.go` 文件。

#### 方式一：使用 Wire

在 resty 客户端目录下的 `ProviderSet`（通常为同级的聚合文件，包含 `wire.NewSet`）中注册：

```go
var ProviderSet = wire.NewSet(
    memberbiz.NewInstance,
    // ... 其他 resty 实例
)
```

在服务层的 `Options` 结构体中引用：

```go
type Options struct {
    MemberBizResty *memberbiz.Instance
    // ... 其他字段
}
```

#### 方式二：不使用 Wire

参考项目现有客户端的初始化方式即可。

### 发送验证码

```go
const (
    UrlCaptchaRpc = "/dubbo/com.douyu.wsd.member.biz.client.rpc.user.CaptchaRpc"
    McBizSuccess  = 20000
)

// SendPhoneCaptcha 发送短信验证码
func (ins *Instance) SendPhoneCaptcha(ctx context.Context, uid uint32, areaCode, phone, ip string) error {
    req := ReqTemplate{
        Jsonrpc: "2.0",
        Method:  "sendPhoneCaptchaV1",
        Params: []PhoneCaptchaReq{{
            CachePre: "your_biz_name",  // 业务标识，区分不同场景
            Ip:       ip,
            Uid:      uid,
            AreaCode: areaCode,
            Phone:    phone,
            McBizClientInfo: ins.generateClientInfo(ctx, ip),
        }},
        Id: 12345678,
    }

    var resp ResTemplate
    output, err := ins.Client.R().
        SetContext(ctx).
        SetBody(req).
        SetResult(&resp).
        Post(UrlCaptchaRpc)

    if err != nil {
        return err
    }
    if output.StatusCode() != http.StatusOK {
        return fmt.Errorf("http error: %d", output.StatusCode())
    }
    if resp.Result != nil && resp.Result.Error != McBizSuccess {
        return fmt.Errorf("[%d] %s", resp.Result.Error, resp.Result.Msg)
    }
    return nil
}

// generateClientInfo 生成客户端信息
func (ins *Instance) generateClientInfo(ctx context.Context, ip string) ClientInfo {
    now := time.Now().Unix() * 1000
    return ClientInfo{
        TimeStamp:  now,
        AppName:    ins.appName,
        IP:         ip,
        Sign:       util.Md5(fmt.Sprintf("appName=%s&secret=%s&timestamp=%d", ins.appName, ins.secret, now)),
        RequestURI: ins.appName,
        TraceID:    log.GetTraceID(ctx),
    }
}
```

### 校验验证码

```go
// CheckPhoneCaptcha 校验短信验证码
func (ins *Instance) CheckPhoneCaptcha(ctx context.Context, uid uint32, areaCode, phone, captcha, ip string) error {
    req := ReqTemplate{
        Jsonrpc: "2.0",
        Method:  "checkPhoneCaptcha",
        Params: []PhoneCaptchaReq{{
            CachePre:     "your_biz_name",
            Ip:           ip,
            Uid:          uid,
            AreaCode:     areaCode,
            Phone:        phone,
            PhoneCaptcha: captcha,
            McBizClientInfo: ins.generateClientInfo(ctx, ip),
        }},
        Id: 12345678,
    }

    var resp ResTemplate
    output, err := ins.Client.R().
        SetContext(ctx).
        SetBody(req).
        SetResult(&resp).
        Post(UrlCaptchaRpc)

    if err != nil {
        return err
    }
    if output.StatusCode() != http.StatusOK {
        return fmt.Errorf("http error: %d", output.StatusCode())
    }
    if resp.Result != nil && resp.Result.Error != McBizSuccess {
        return fmt.Errorf("[%d] %s", resp.Result.Error, resp.Result.Msg)
    }
    return nil
}
```

---

## Java 语言实现

### Maven 依赖

```xml
<!-- 会员中台通用业务（短信验证码发送和校验等） -->
<dependency>
    <groupId>com.douyu.wsd</groupId>
    <artifactId>wsd-member-biz-client-java</artifactId>
    <version>1.0.14-SNAPSHOT</version>
</dependency>
```

### Dubbo 消费者配置

```java
import com.alibaba.boot.dubbo.annotation.DubboConsumer;
import com.douyu.wsd.member.biz.client.rpc.user.CaptchaRpc;

@Service
public class SmsServiceImpl implements SmsService {

    @DubboConsumer(check = false, timeout = 3000, retries = 3, version = "0.0.1")
    private CaptchaRpc captchaRpc;

    private static final int MC_SUC_CODE = 20000;
    
    @Value("${douyu.appname}")
    private String appName;
    
    private static final String LOCAL_IP = ServletUtils.getLocalIp();
}
```

### 发送验证码

```java
import com.douyu.wsd.member.biz.client.vo.McBizResultVo;
import com.douyu.wsd.member.biz.client.vo.req.McBizClientInfo;
import com.douyu.wsd.member.biz.client.vo.req.user.PhoneCaptchaReq;

/**
 * 发送短信验证码
 */
public boolean sendSmsCode(Integer uid, String ipAddress) {
    PhoneCaptchaReq req = new PhoneCaptchaReq();
    req.setMcBizClientInfo(getDefaultClientInfo());
    req.setCachePre("your_biz_name");  // 业务标识
    req.setUseBindPhone(true);          // 使用用户绑定手机号
    req.setIp(ipAddress);
    req.setUid(uid);
    // 可选：指定模板
    // req.setTid(97);
    // req.setTVals(Arrays.asList("变量1", "变量2"));

    try {
        McBizResultVo res = captchaRpc.sendPhoneCaptchaV1(req);
        if (res == null || res.getError() != MC_SUC_CODE) {
            log.warn("发送短信验证码失败: uid={}, error={}", uid, res != null ? res.getError() : "null");
            return false;
        }
        return true;
    } catch (Exception e) {
        log.error("发送短信验证码异常: uid={}", uid, e);
        return false;
    }
}

private McBizClientInfo getDefaultClientInfo() {
    return new McBizClientInfo(
        appName,
        System.currentTimeMillis(),
        "sign",
        LOCAL_IP,
        "req",
        UUID.randomUUID().toString()
    );
}
```

### 校验验证码

```java
/**
 * 校验短信验证码
 */
public boolean checkSmsCode(Integer uid, String smsCode, String ipAddress) {
    PhoneCaptchaReq req = new PhoneCaptchaReq();
    req.setMcBizClientInfo(getDefaultClientInfo());
    req.setCachePre("your_biz_name");
    req.setUseBindPhone(true);
    req.setIp(ipAddress);
    req.setUid(uid);
    req.setPhoneCaptcha(smsCode);

    try {
        McBizResultVo res = captchaRpc.checkPhoneCaptcha(req);
        if (res == null || res.getError() != MC_SUC_CODE) {
            log.warn("校验短信验证码失败: uid={}, error={}", uid, res != null ? res.getError() : "null");
            return false;
        }
        return true;
    } catch (Exception e) {
        log.error("校验短信验证码异常: uid={}", uid, e);
        return false;
    }
}
```

### CaptchaRpc 接口说明

| 方法 | 说明 |
|------|------|
| `sendPhoneCaptchaV1` | 发送短信验证码（推荐） |
| `checkPhoneCaptcha` | 校验短信验证码 |

### PhoneCaptchaReq 参数说明

| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| `cachePre` | string | 是 | 缓存前缀，用于区分不同业务场景 |
| `uid` | int | 是 | 用户 UID |
| `ip` | string | 是 | 用户 IP（用于防刷限制） |
| `useBindPhone` | bool | 否 | true=使用用户绑定手机号发送 |
| `phone` | string | 否 | 手机号（与 useBindPhone 二选一） |
| `areaCode` | string | 否 | 手机区号（传 phone 时必填） |
| `tid` | int | 否 | 短信模板 ID |
| `tVals` | []string | 否 | 模板变量值 |
| `phoneCaptcha` | string | 否 | 验证码（校验时填写） |
| `limitUid` | int | 否 | 限制策略：0=全部 1=只限成功 2=只限失败 3=不限 |
