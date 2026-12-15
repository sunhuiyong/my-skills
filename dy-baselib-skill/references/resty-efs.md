# HTTP 文件上传服务（EFS）

## 概述

`efs` 是斗鱼文件存储服务（External File Storage）的 Go SDK，通过 HTTP（resty）协议访问 `resuploader` 服务。
提供文件上传、临时访问 URL 生成、文件删除、批量操作等能力，底层基于阿里云 OSS / 腾讯云 COS 存储。

**适用场景：**
- 用户上传头像、身份证、封面等图片
- 上传视频、音频、文档等各类文件
- 私有文件需要临时访问 URL 的场景
- 需要批量获取临时访问 URL 的场景

## 服务环境

| 环境 | 地址 | 备注 |
|------|------|------|
| 线下 | `http://live.resuploader.dz11.com` | 测试环境 |
| 线上（阿里云） | `http://wsd-cloudPlatform-srv-resuploader-php.prod.ali.oyw` | 阿里云机房内网 |
| 线上（公网） | `https://resuploader.douyucdn.cn` | 武汉办公网（需 HTTPS） |
| 线上（北京 IDC） | `http://wsd-resuploader-php-srv.bj01` | 北京 IDC 机房 |

## 配置

> **配置文件定位：** 在项目中搜索 `*.toml` 或 `minerva.resty` 关键字，定位现有配置文件

在配置文件中添加：

```toml
[minerva.resty.efs]
    addr = "http://live.resuploader.dz11.com"   # 服务地址
    timeout = "5s"                               # 请求超时
    retryCount = 0                               # 重试次数
    debug = true                                 # 调试模式
    enableTrace = true                           # 链路追踪
    aid = "your_app_id"                          # 应用 ID（邮件申请）
    secret = "your_app_secret"                   # 应用密钥（邮件申请）
    saveDir = "your_save_dir"                    # 默认存储目录
    is_public = 0                                # 0=私有读 1=公有读
```

**配置说明：**
- `aid` / `secret`：需通过邮件申请，参考 [申请模板](https://doc.douyu.tv/ddse/preview/share/c2ddeade183596fb08a4?sid=229&shareType=1)
- `is_public`：公有读文件可直接通过 URL 访问；私有读文件需使用临时访问 URL
- **⚠️ 重要：** 如果 bucket 是私有的，`is_public` **必须**设置为 `0`（私有读），否则会导致文件泄漏的风险
- 生产环境建议使用内网地址以提升性能

## 安装依赖

EFS SDK 来自 `minerva-contrib` 仓库，需手动执行 `go get` 下载。

**版本号以当前项目 `go.mod` 中 `minerva-contrib` 的版本为准**，例如：

```bash
# 先查看当前项目 go.mod 中的版本
grep minerva-contrib go.mod
# 输出示例：git.dz11.com/vega/minerva-contrib v1.8.9

# 使用相同版本下载 efs 子包
go get git.dz11.com/vega/minerva-contrib/efs@<上面查到的版本>
# 例如：
go get git.dz11.com/vega/minerva-contrib/efs@v1.8.9
```

如果项目使用 vendor 模式，还需同步到 vendor 目录：

```bash
go mod vendor
```

## 初始化

> **路径自动识别：** 
> 1. 在当前项目中搜索 `resty.StdNew` 或 `resty.Invoker`，定位现有 resty 客户端目录（通常为 `internal/pkg/resty/`）
> 2. 在该目录下新建 `efs/` 子目录，创建 `efs.go` 实现初始化
> 3. 若项目中无现有 resty 客户端，可参考 `internal/pkg/resty/` 或 `internal/pkg/hrpc/` 等目录结构新建

```go
package efs

import (
    "context"
    "encoding/base64"
    "errors"

    efsContrib "git.dz11.com/vega/minerva-contrib/efs"
    "git.dz11.com/vega/minerva/cfg"
    "git.dz11.com/vega/minerva/client/resty"
    "git.dz11.com/vega/minerva/log"
    "go.uber.org/zap"
)

type Instance struct {
    efsIns *efsContrib.Instance
}

func NewInstance() *Instance {
    ins := efsContrib.Init(
        efsContrib.ID(cfg.GetString("minerva.resty.efs.aid")),           // 应用 ID
        efsContrib.Secret(cfg.GetString("minerva.resty.efs.secret")),   // 应用密钥
        efsContrib.Client(resty.StdNew("efs")),                          // resty 客户端
        efsContrib.IsPublic(cfg.GetInt("minerva.resty.efs.is_public")), // 公私有设置
        efsContrib.Name("douyu"),                                        // 应用名称
    )
    return &Instance{
        efsIns: ins,
    }
}
```

> **注意**：以下所有 `Instance` 方法均属于同一个 `package efs` 文件，生成代码时**不要重复声明 `package`**。"请求/响应结构体"部分为 SDK 类型说明（来自 `efsContrib` 包），仅供参考，不需要用户自行定义。

**关键点：**
- `resty.StdNew("efs")` 的参数对应 TOML 配置中的 `[minerva.resty.efs]`
- SDK 来自 `git.dz11.com/vega/minerva-contrib/efs`

## 依赖注入

> **检测项目依赖注入方式：** 搜索项目中是否存在 `wire.go` 或 `wire_gen.go` 文件。

### 方式一：使用 Wire

在 resty 客户端目录下的 `ProviderSet`（通常为同级的聚合文件，包含 `wire.NewSet`）中注册：

```go
var ProviderSet = wire.NewSet(
    efs.NewInstance,
    // ... 其他 resty 实例
)
```

在服务层的 `Options` 结构体中引用：

```go
type Options struct {
    EfsResty *efs.Instance
    // ... 其他字段
}
```

### 方式二：不使用 Wire

参考项目现有客户端的初始化方式即可。

## 可用方法

| 方法 | 说明 | 接口路径 | 使用场景 |
|------|------|----------|----------|
| `PutFile` | 上传文件（简单） | `/Resource/Dss/put` | 上传图片、文件，无需额外参数 |
| `PutFileExtra` | 上传文件（带参数） | `/Resource/Dss/put` | 上传时指定目录、压缩比、上传者 IP 等 |
| `GetTmpURL` | 获取临时访问 URL | `/Resource/Dss/GetTempUrl` | 私有文件需要临时访问时 |
| `GetTmpURLExtra` | 获取临时访问 URL（带参数） | `/Resource/Dss/GetTempUrl` | 指定是否返回内网地址 |
| `BatchGetTempUrl` | 批量获取临时访问 URL | `/api/storage/dss/batchGetTempUrl` | 批量获取私有文件访问 URL |
| `BatchGetTempUrlExtra` | 批量获取临时访问 URL（带参数） | `/api/storage/dss/batchGetTempUrl` | 批量获取，指定内网/公网地址 |
| `Del` | 删除文件 | `/Resource/Dss/Del` | 删除已上传的文件 |
| `GetSignedUrl4Put` | 获取预签名上传 URL | `/Resource/Dss/GetSignedUrl4Put` | 客户端直传 OSS 场景 |
| `GetUploadToken` | 获取 STS Token | `/api/storage/dss/getUploadToken` | 客户端直传（腾讯云 COS / 阿里云 OSS） |

### 请求/响应结构体

```go
// PutFileExtraParamReq 上传文件附加参数
type PutFileExtraParamReq struct {
    UploaderIP   *string `json:"uploaderIp,omitempty"`   // 上传者 IP（新版接口必填，传用户真实 IP）
    UID          *int    `json:"uid,omitempty"`           // 上传用户 UID（可选）
    SaveDir      *string `json:"saveDir,omitempty"`       // 存储目录（不填则使用 TOML 中 saveDir 配置）
    Optimize     *int    `json:"optimize,omitempty"`      // 图片压缩比 1-100，数值越小压缩越大（仅图片有效）
    Expires      *string `json:"expires,omitempty"`       // GMT 格式过期时间点
    CacheControl *int    `json:"cacheControl,omitempty"`  // Cache-Control 时长（秒）
}

// GetTmpURLExtraParamReq 获取临时 URL 附加参数
type GetTmpURLExtraParamReq struct {
    FileType    *int `json:"fileType,omitempty"`    // 0=文件 ID（默认），1=文件完整 URL
    IntranetURL *int `json:"intranetUrl,omitempty"` // 1=返回内网地址
}

// BatchGetTempUrlExtraParamReq 批量获取临时 URL 附加参数
type BatchGetTempUrlExtraParamReq struct {
    IntranetURL *int `json:"intranetUrl,omitempty"` // 1=返回内网地址
}

// PutFileData 上传响应
type PutFileData struct {
    OriginalRid string `json:"original_rid"` // 文件 ID（可用于获取临时 URL 或删除）
    OriginalMd5 string `json:"original_md5"` // 文件 MD5 校验值
    Original    string `json:"original"`     // 文件访问 URL（公有文件可直接使用）
}

// GetTmpURLData 临时 URL 响应
type GetTmpURLData struct {
    TempURL string `json:"temp_url"` // 临时访问 URL
    Expire  int    `json:"expire"`   // 有效期（秒）
}

// BatchGetTempUrlData 批量临时 URL 响应
type BatchGetTempUrlData struct {
    TempURLs map[string]string `json:"temp_urls"` // fileId -> tempURL 映射
}

// GetSignedUrl4PutData 预签名上传 URL 响应
type GetSignedUrl4PutData struct {
    SignedURL string `json:"signed_url"` // 预签名 URL，客户端直接 PUT 上传
    Key       string `json:"key"`        // 对象存储 key，上传完成后回传服务端
}

// GetUploadTokenData STS Token 响应
type GetUploadTokenData struct {
    AccessKeyID     string `json:"access_key_id"`     // STS AccessKeyId
    AccessKeySecret string `json:"access_key_secret"`  // STS AccessKeySecret
    SecurityToken   string `json:"security_token"`    // STS Token
    Bucket          string `json:"bucket"`             // 存储桶名称
    Endpoint        string `json:"endpoint"`           // 存储服务 Endpoint
    Key             string `json:"key"`                // 对象存储 key
    Expiration      string `json:"expiration"`         // Token 过期时间
}
```

### PutFile — 简单上传

```go
// PutFile 简单上传文件，无需额外参数
// fileBytes: 文件内容；fileName: 文件名（含扩展名，如 avatar.jpg）
// 返回值：PutFileData.Original 为访问 URL，PutFileData.OriginalRid 为文件 ID
func (ins *Instance) PutFile(ctx context.Context, fileBytes []byte, fileName string) (*efsContrib.PutFileData, error) {
    res, err := ins.efsIns.PutFile(ctx, fileBytes, fileName)
    if err != nil {
        log.L(ctx).Error("efs PutFile failed", zap.String("fileName", fileName), zap.Error(err))
        return nil, err
    }
    return res, nil
}
```

### PutFileExtra — 带参数上传

```go
// PutFileExtra 上传文件，支持指定存储目录、压缩比、上传者 IP 等
// extra.UploaderIP: 上传者 IP（新版接口必填，传用户真实 IP）
// extra.SaveDir:    存储目录（不填则使用 TOML 中 saveDir 配置）
// extra.Optimize:   图片压缩比 1-100（数值越小压缩越大，仅对图片生效）
// extra.UID:        上传用户 UID（可选，用于追踪）
func (ins *Instance) PutFileExtra(ctx context.Context, fileBytes []byte, fileName string, extra efsContrib.PutFileExtraParamReq) (*efsContrib.PutFileData, error) {
    res, err := ins.efsIns.PutFileExtra(ctx, fileBytes, fileName, extra)
    if err != nil {
        log.L(ctx).Error("efs PutFileExtra failed", zap.String("fileName", fileName), zap.Error(err))
        return nil, err
    }
    return res, nil
}
```

### GetTmpURL — 获取临时访问 URL

```go
// GetTmpURL 获取私有文件的临时访问 URL
// fileId: 文件 ID（OriginalRid）或文件路径
// expire: 有效期（秒），建议 300-3600
// ⚠️ is_public=0 的私有文件必须通过此方法获取 URL，不能直接使用 Original
func (ins *Instance) GetTmpURL(ctx context.Context, fileId string, expire int) (*efsContrib.GetTmpURLData, error) {
    res, err := ins.efsIns.GetTmpURL(ctx, fileId, expire)
    if err != nil {
        log.L(ctx).Error("efs GetTmpURL failed", zap.String("fileId", fileId), zap.Error(err))
        return nil, err
    }
    return res, nil
}
```

### GetTmpURLExtra — 获取临时访问 URL（带参数）

```go
// GetTmpURLExtra 获取临时访问 URL，支持指定输入类型和内/外网地址
// extra.FileType:    0=文件 ID（默认），1=文件完整 URL
// extra.IntranetURL: 1=返回内网地址（服务端内部访问时使用）
func (ins *Instance) GetTmpURLExtra(ctx context.Context, fileId string, expire int, extra efsContrib.GetTmpURLExtraParamReq) (*efsContrib.GetTmpURLData, error) {
    res, err := ins.efsIns.GetTmpURLExtra(ctx, fileId, expire, extra)
    if err != nil {
        log.L(ctx).Error("efs GetTmpURLExtra failed", zap.String("fileId", fileId), zap.Error(err))
        return nil, err
    }
    return res, nil
}
```

### BatchGetTempUrl — 批量获取临时访问 URL

```go
// BatchGetTempUrl 批量获取私有文件的临时访问 URL
// fileIds: 文件 ID 或路径列表；expire: 有效期（秒）
// 返回值：BatchGetTempUrlData.TempURLs 为 map[fileId]tempURL
func (ins *Instance) BatchGetTempUrl(ctx context.Context, fileIds []string, expire int) (*efsContrib.BatchGetTempUrlData, error) {
    res, err := ins.efsIns.BatchGetTempUrl(ctx, fileIds, expire)
    if err != nil {
        log.L(ctx).Error("efs BatchGetTempUrl failed", zap.Int("count", len(fileIds)), zap.Error(err))
        return nil, err
    }
    return res, nil
}
```

### BatchGetTempUrlExtra — 批量获取临时访问 URL（带参数）

```go
// BatchGetTempUrlExtra 批量获取临时访问 URL，支持指定内/外网地址
// extra.IntranetURL: 1=返回内网地址
func (ins *Instance) BatchGetTempUrlExtra(ctx context.Context, fileIds []string, expire int, extra efsContrib.BatchGetTempUrlExtraParamReq) (*efsContrib.BatchGetTempUrlData, error) {
    res, err := ins.efsIns.BatchGetTempUrlExtra(ctx, fileIds, expire, extra)
    if err != nil {
        log.L(ctx).Error("efs BatchGetTempUrlExtra failed", zap.Int("count", len(fileIds)), zap.Error(err))
        return nil, err
    }
    return res, nil
}
```

### Del — 删除文件

```go
// Del 删除已上传的文件
// filePath 格式：/appid/2024/01/01/xxx.jpg（注意最前面的 / 必须有）
// filePath 可从 PutFileData.Original URL 路径部分获取，或使用 PutFileData.OriginalRid
func (ins *Instance) Del(ctx context.Context, filePath string) error {
    err := ins.efsIns.Del(ctx, filePath)
    if err != nil {
        log.L(ctx).Error("efs Del failed", zap.String("filePath", filePath), zap.Error(err))
        return err
    }
    return nil
}
```

### GetSignedUrl4Put — 获取预签名上传 URL

```go
// GetSignedUrl4Put 获取预签名上传 URL，客户端可直接 PUT 上传至 OSS，无需经过服务端中转
// fileName: 文件名（含扩展名）
// 返回值：SignedURL 供客户端直接 PUT；Key 用于上传完成后回传服务端存储
func (ins *Instance) GetSignedUrl4Put(ctx context.Context, fileName string) (*efsContrib.GetSignedUrl4PutData, error) {
    res, err := ins.efsIns.GetSignedUrl4Put(ctx, fileName)
    if err != nil {
        log.L(ctx).Error("efs GetSignedUrl4Put failed", zap.String("fileName", fileName), zap.Error(err))
        return nil, err
    }
    return res, nil
}
```

### GetUploadToken — 获取 STS Token

```go
// GetUploadToken 获取 STS 临时凭证，用于客户端直传腾讯云 COS / 阿里云 OSS
// fileName: 文件名（含扩展名），决定对象存储的 key
// 返回值包含 AccessKeyId / AccessKeySecret / SecurityToken，有效期通常 15 分钟
func (ins *Instance) GetUploadToken(ctx context.Context, fileName string) (*efsContrib.GetUploadTokenData, error) {
    res, err := ins.efsIns.GetUploadToken(ctx, fileName)
    if err != nil {
        log.L(ctx).Error("efs GetUploadToken failed", zap.String("fileName", fileName), zap.Error(err))
        return nil, err
    }
    return res, nil
}
```

## 调用示例

### 1. 简单上传文件

```go
// 场景：上传用户头像、封面等简单文件
func (s *Service) UploadAvatar(ctx context.Context, fileBytes []byte, fileName string) (string, error) {
    res, err := s.opts.EfsResty.PutFile(ctx, fileBytes, fileName)
    if err != nil {
        log.L(ctx).Error("UploadAvatar failed", zap.Error(err))
        return "", err
    }
    // res.Original 为文件访问 URL
    // res.OriginalRid 为文件 ID（用于后续获取临时 URL 或删除）
    return res.Original, nil
}
```

### 2. 带参数上传文件

```go
import efsContrib "git.dz11.com/vega/minerva-contrib/efs"

// 场景：上传身份证图片，指定存储目录、上传者 IP、用户 UID
func (s *Service) UploadIDCard(ctx context.Context, uid uint32, userIP string, fileBytes []byte, fileName string) (string, string, error) {
    res, err := s.opts.EfsResty.PutFileExtra(ctx, fileBytes, fileName, efsContrib.PutFileExtraParamReq{
        UploaderIP: String(userIP),           // 上传者 IP（必填）
        UID:        Int(int(uid)),            // 用户 UID
        SaveDir:    String("dy_id_card"),     // 存储目录
        Optimize:   Int(80),                  // 图片压缩比（1-100，数值越小压缩越高）
    })
    if err != nil {
        log.L(ctx).Error("UploadIDCard failed", zap.Error(err))
        return "", "", err
    }
    return res.Original, res.OriginalRid, nil
}

// 辅助函数：创建字符串指针
func String(s string) *string { return &s }
func Int(i int) *int { return &i }
```

### 3. 获取私有文件临时访问 URL

```go
// 场景：私有文件需要给用户临时访问（如身份证图片展示）
func (s *Service) GetPrivateFileURL(ctx context.Context, fileId string) (string, error) {
    // fileId 可以是文件 ID（OriginalRid）或文件路径
    // expire 为有效期（秒），默认 300 秒
    data, err := s.opts.EfsResty.GetTmpURL(ctx, fileId, 300)
    if err != nil {
        log.L(ctx).Error("GetPrivateFileURL failed", zap.Error(err))
        return "", err
    }
    return data.TempURL, nil
}
```

### 4. 获取临时 URL（指定文件类型）

```go
// 场景：通过完整 URL 获取临时访问地址
func (s *Service) GetTempURLByPath(ctx context.Context, fileURL string) (string, error) {
    fileType := 1  // 0=文件 ID, 1=文件 URL
    data, err := s.opts.EfsResty.GetTmpURLExtra(ctx, fileURL, 3600, efsContrib.GetTmpURLExtraParamReq{
        FileType: &fileType,
    })
    if err != nil {
        log.L(ctx).Error("GetTempURLByPath failed", zap.Error(err))
        return "", err
    }
    return data.TempURL, nil
}
```

### 5. 批量获取临时访问 URL

```go
// 场景：列表页展示多个私有文件
func (s *Service) BatchGetTempURLs(ctx context.Context, fileIds []string) (map[string]string, error) {
    data, err := s.opts.EfsResty.BatchGetTempUrl(ctx, fileIds, 300)
    if err != nil {
        log.L(ctx).Error("BatchGetTempURLs failed", zap.Error(err))
        return nil, err
    }
    // data.TempURLs 是 map[fileId]tempURL
    return data.TempURLs, nil
}
```

### 6. 删除文件

```go
// 场景：用户删除已上传的文件
func (s *Service) DeleteFile(ctx context.Context, filePath string) error {
    // filePath 格式：/appid/2024/01/01/xxx.jpg（注意最前面的 / 必须有）
    err := s.opts.EfsResty.Del(ctx, filePath)
    if err != nil {
        log.L(ctx).Error("DeleteFile failed", zap.String("filePath", filePath), zap.Error(err))
        return err
    }
    return nil
}
```

### 7. 上传 Base64 图片

```go
// 场景：前端传来 Base64 编码的图片
func (s *Service) UploadBase64Image(ctx context.Context, base64Content string, fileName string) (string, error) {
    // 解码 Base64
    imgBytes, err := base64.StdEncoding.DecodeString(base64Content)
    if err != nil {
        return "", err
    }
    
    res, err := s.opts.EfsResty.PutFile(ctx, imgBytes, fileName)
    if err != nil {
        return "", err
    }
    return res.Original, nil
}
```

## 注意事项

1. **app_id / secret 申请**：需通过邮件申请，不可使用他人的凭证
2. **上传者 IP**：新版接口（`/Resource/Object/Put`）必须传 `uploader_ip` 参数
3. **文件验证**：调用前应在客户端验证文件格式和大小
4. **私有文件访问**：私有文件（`is_public=0`）必须使用临时访问 URL
5. **文件路径格式**：删除文件时，路径格式为 `/appid/2024/01/01/xxx.jpg`，注意最前面的 `/`
6. **公有文件确认**：公有存储需要调用确认接口（`/api/storage/report/fileUploadCommit`）
7. **签名计算**：SDK 内部自动处理签名，无需手动计算

## 相关文档

- [文件上传服务接入文档](https://doc.douyu.tv/ddse/preview/share/d85174e9d8d4de65d2fc?sid=229&shareType=1)
- [minerva-contrib/efs SDK](https://git.dz11.com/vega/minerva-contrib/-/tree/master/efs)
- [app_id / secret 申请模板](https://doc.douyu.tv/ddse/preview/share/c2ddeade183596fb08a4?sid=229&shareType=1)
