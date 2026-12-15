# gRPC 视频信息服务（videoinfo）

## 概述

`videoinfo` 是视频信息查询服务，通过 gRPC（gusty）协议访问 `wsd-vod-srv-info-go` 服务。
提供按视频 ID（vid）批量查询视频基础信息、详情、热度、转码信息、UP主信息等能力。

**服务特点**：每个查询方法都有两个版本：
- **带缓存版本**（如 `MGetVideoBases`）：优先从服务端缓存读取，性能更好
- **不带缓存版本**（后缀 `Nc`，如 `MGetVideoBasesNc`）：直接查库，数据实时性更高

## 配置

> **配置文件定位：** 在项目中搜索 `*.toml` 或 `minerva.grpc` 关键字，定位现有配置文件

在配置文件中添加：

```toml
[minerva.grpc.videoinfo]
    addr = "grpc:wsd-vod-srv-info-go:v1:live"
    timeout = "3s"
```

- `addr`：gRPC 服务地址，格式为 `grpc:<服务名>:<版本>:<环境>`
- `timeout`：请求超时时间

## 安装依赖

videoinfo 服务的 proto 包来自 `wsd/proto` 仓库，需手动执行 `go get` 下载。

**版本号以当前项目 `go.mod` 中 `wsd/proto` 的版本为准**，例如：

```bash
# 先查看当前项目 go.mod 中的版本
grep wsd/proto go.mod
# 输出示例：git.dz11.com/wsd/proto v0.0.0-20260525030528-38e099bd0297

# 使用相同版本下载
go get git.dz11.com/wsd/proto@<上面查到的版本>
# 例如：
go get git.dz11.com/wsd/proto@v0.0.0-20260525030528-38e099bd0297
```

如果项目使用 vendor 模式，还需同步到 vendor 目录：

```bash
go mod vendor
```

## 初始化

> **路径自动识别：** 在当前项目中搜索包含 `gusty.Invoker` 调用的 Go 包，即为 gRPC 客户端所在目录。

```go
package videoinfo

import (
    "git.dz11.com/vega/minerva/client/gusty/v2"
    pb "git.dz11.com/wsd/proto/gen/go/vod/srv/info"
)

type Instance struct {
    cc pb.VideoInfoServiceClient
}

func NewInstance() *Instance {
    return &Instance{
        // 通过 gusty.Invoker 创建 gRPC 连接，key 对应配置中 [minerva.grpc.videoinfo]
        cc: pb.NewVideoInfoServiceClient(gusty.Invoker("videoinfo")),
    }
}
```

> **注意**：以下所有 `Instance` 方法均属于同一个 `package videoinfo` 文件，生成代码时**不要重复声明 `package`**。"返回数据结构"部分为 proto 生成类型说明（来自 `pb` 包），仅供参考，不需要用户自行定义。

**关键点：**
- `gusty.Invoker("videoinfo")` 的参数对应 TOML 配置中的 `[minerva.grpc.videoinfo]`
- proto 生成的 Client 接口来自 `git.dz11.com/wsd/proto/gen/go/vod/srv/info`

## 依赖注入

> **检测项目依赖注入方式：** 搜索项目中是否存在 `wire.go` 或 `wire_gen.go` 文件。

### 方式一：使用 Wire

在 gRPC 客户端目录下的 `ProviderSet`（通常为同级的聚合文件，包含 `wire.NewSet`）中注册：

```go
var ProviderSet = wire.NewSet(
    videoinfo.NewInstance,
    // ... 其他 gRPC 实例
)
```

在服务层的 `Options` 结构体中引用：

```go
type Options struct {
    VideoInfoGrpc *videoinfo.Instance
    // ... 其他字段
}
```

### 方式二：不使用 Wire

参考项目现有客户端的初始化方式即可。

## 可用方法

### 查询类方法

| 方法 | 说明 | 带缓存 | 不带缓存 |
|------|------|--------|----------|
| 视频基础信息 | 查询 `videos_union_id` 表中的基础信息 | `MGetVideoBases` | `MGetVideoBasesNc` |
| 视频信息 | 基础信息 + `videos_*` 表信息 + 播放量 | `MGetVideoInfos` | `MGetVideoInfosNc` |
| 视频详情 | 完整信息（基础+视频+附属+热度+UP主） | `MGetVideoDetails` | `MGetVideoDetailsNc` |
| 视频详情含标注 | 完整信息 + 视频标注 | `MGetVideoDetailsAndAnnotations` | - |
| 视频附属信息 | 查询 `video_attach` 表中的附属信息 | `MGetVideoAttachs` | `MGetVideoAttachsNc` |
| 视频热度 | 查询热度、播放量、弹幕数、点赞数等 | `MGetVideoHots` | `MGetVideoHotsNc` |
| 视频转码信息 | 查询转码后的视频信息 | `MGetVideoTrans` | `MGetVideoTransNc` |
| 视频播放量 | 仅查询播放量 | `MGetVideoViewNums` | `MGetVideoViewNumsNc` |
| UP主信息 | 按 UID 查询 UP 主信息 | `MGetVideoUps` | `MGetVideoUpsNc` |

## 返回数据结构

### VideoUnionData（基础信息）

```go
type VideoUnionData struct {
    Vid        uint64  // 视频 ID
    ProxyUid   uint64  // 代理用户 ID
    Cid1       uint32  // 一级分类 ID
    Cid2       uint32  // 二级分类 ID
    Uid        uint32  // 用户 ID
    Ctime      uint32  // 创建时间（时间戳）
    Utime      uint32  // 更新时间（时间戳）
    Status     uint32  // 视频状态
    IsReAudit  uint32  // 是否重新审核
    IsReplay   uint64  // 是否回放
    IsVertical uint32  // 是否竖屏
    IsShort    uint32  // 是否短视频
    TopicId    uint32  // 话题 ID
    Source     uint32  // 来源
    VideoType  uint32  // 视频类型
    Type1      uint32  // 类型1
    Type2      uint32  // 类型2
    ShowId     uint64  // 展示 ID
    StartTime  uint32  // 开始时间
    IsFirst    uint32  // 是否首发
    Tag2       uint64  // 标签2
    Ptime      uint32  // 发布时间
}
```

### VideoData（视频表信息）

```go
type VideoData struct {
    Vid             uint64    // 视频 ID
    Title           string    // 标题
    VideoPic        string    // 封面图
    VerPic          string    // 竖版封面
    Bucket          string    // 存储桶
    Vname           string    // 视频名称
    WsVideoPic      string    // WS 封面图
    Mimetype        string    // MIME 类型
    VideoUrl        string    // 视频 URL
    Fname           string    // 文件名
    Fsize           uint64    // 文件大小
    Contents        string    // 内容描述
    VideoDuration   float64   // 视频时长（秒）
    ThumbVideoMedia string    // 缩略图媒体
    ViewThumb       []string  // 视图缩略图列表
    Tags            string    // 标签
    CompanyType     uint32    // 公司类型
}
```

### VideoHotData（热度信息）

```go
type VideoHotData struct {
    HotNum     uint64  // 热度值
    ViewNum    uint64  // 播放量
    BarrageNum uint64  // 弹幕数
    UpNum      uint64  // 点赞数
    CollectNum uint64  // 收藏数
}
```

### VideoAttachData（附属信息）

```go
type VideoAttachData struct {
    Vid               uint64  // 视频 ID
    VideoAttr         uint32  // 视频属性
    VideoAttrVal      string  // 属性值
    WatermarkPosition uint32  // 水印位置
    IsOriginal        uint32  // 是否原创
    IsAi              uint32  // 是否 AI 生成
}
```

### VideoUpData（UP主信息）

```go
type VideoUpData struct {
    Uid      uint64  // 用户 ID
    UpId     string  // UP 主 ID
    Rid      uint32  // 房间 ID
    Nickname string  // 昵称
    Avatar   string  // 头像
}
```

### VideoDetailDat（完整详情）

```go
type VideoDetailDat struct {
    Base   *VideoUnionData   // 基础信息
    Info   *VideoData        // 视频表信息
    Attach *VideoAttachData  // 附属信息
    Hot    *VideoHotData     // 热度信息
    Up     *VideoUpData      // UP 主信息
    HashId string            // Hash ID
}
```

## 调用示例

### 1. 批量查询视频基础信息（带缓存）

```go
// 场景：根据视频 ID 批量查询基础信息，优先使用缓存
func (i *Instance) MGetVideoBases(ctx context.Context, vids []uint64) (map[uint64]*pb.VideoBaseDat, error) {
    res, err := i.cc.MGetVideoBases(ctx, &pb.MGetVideoBasesReq{
        Vids: vids,
    })
    if err != nil {
        return nil, err
    }
    if res.GetError() != 0 {
        return nil, fmt.Errorf("MGetVideoBases error: %d, msg: %s", res.GetError(), res.GetMsg())
    }
    return res.GetData(), nil
}

// 使用
videoMap, err := i.VideoInfoGrpc.MGetVideoBases(ctx, []uint64{12345, 67890})
if err != nil {
    log.L(ctx).Error("MGetVideoBases failed", zap.Error(err))
    return nil, err
}
for vid, data := range videoMap {
    base := data.GetBase()
    fmt.Printf("vid: %d, status: %d, cid1: %d\n", base.GetVid(), base.GetStatus(), base.GetCid1())
}
```

### 2. 批量查询视频基础信息（不带缓存）

```go
// 场景：需要实时数据，跳过缓存直接查库
func (i *Instance) MGetVideoBasesNc(ctx context.Context, vids []uint64) (map[uint64]*pb.VideoBaseDat, error) {
    res, err := i.cc.MGetVideoBasesNc(ctx, &pb.MGetVideoBasesReq{
        Vids: vids,
    })
    if err != nil {
        return nil, err
    }
    if res.GetError() != 0 {
        return nil, fmt.Errorf("MGetVideoBasesNc error: %d, msg: %s", res.GetError(), res.GetMsg())
    }
    return res.GetData(), nil
}
```

### 3. 批量查询视频信息（含播放量）

```go
// 场景：查询视频信息，包含基础信息 + 视频表信息 + 播放量
// 带缓存版本
func (i *Instance) MGetVideoInfos(ctx context.Context, vids []uint64) (map[uint64]*pb.VideoInfoDat, error) {
    res, err := i.cc.MGetVideoInfos(ctx, &pb.MGetVideoInfosReq{
        Vids: vids,
    })
    if err != nil {
        return nil, err
    }
    if res.GetError() != 0 {
        return nil, fmt.Errorf("MGetVideoInfos error: %d, msg: %s", res.GetError(), res.GetMsg())
    }
    return res.GetData(), nil
}

// 使用
infoMap, err := i.VideoInfoGrpc.MGetVideoInfos(ctx, []uint64{12345})
if err != nil {
    return nil, err
}
for vid, data := range infoMap {
    info := data.GetInfo()
    fmt.Printf("vid: %d, title: %s, viewNum: %d\n", vid, info.GetTitle(), data.GetViewNum())
}
```

### 4. 批量查询视频完整详情

```go
// 场景：一次性获取视频的所有信息（基础+视频+附属+热度+UP主）
// 带缓存版本
func (i *Instance) MGetVideoDetails(ctx context.Context, vids []uint64) (map[uint64]*pb.VideoDetailDat, error) {
    res, err := i.cc.MGetVideoDetails(ctx, &pb.MGetVideoDetailsReq{
        Vids: vids,
    })
    if err != nil {
        return nil, err
    }
    if res.GetError() != 0 {
        return nil, fmt.Errorf("MGetVideoDetails error: %d, msg: %s", res.GetError(), res.GetMsg())
    }
    return res.GetData(), nil
}

// 不带缓存版本（需要实时数据时使用）
func (i *Instance) MGetVideoDetailsNc(ctx context.Context, vids []uint64) (map[uint64]*pb.VideoDetailDat, error) {
    res, err := i.cc.MGetVideoDetailsNc(ctx, &pb.MGetVideoDetailsReq{
        Vids: vids,
    })
    if err != nil {
        return nil, err
    }
    if res.GetError() != 0 {
        return nil, fmt.Errorf("MGetVideoDetailsNc error: %d, msg: %s", res.GetError(), res.GetMsg())
    }
    return res.GetData(), nil
}

// 使用
detailMap, err := i.VideoInfoGrpc.MGetVideoDetails(ctx, []uint64{12345})
if err != nil {
    return nil, err
}
for vid, detail := range detailMap {
    base := detail.GetBase()
    info := detail.GetInfo()
    hot := detail.GetHot()
    up := detail.GetUp()
    fmt.Printf("vid: %d, title: %s, viewNum: %d, upName: %s\n", 
        vid, info.GetTitle(), hot.GetViewNum(), up.GetNickname())
}
```

### 5. 批量查询视频热度

```go
// 带缓存版本
func (i *Instance) MGetVideoHots(ctx context.Context, vids []uint64) (map[uint64]*pb.VideoHotData, error) {
    res, err := i.cc.MGetVideoHots(ctx, &pb.MGetVideoHotsReq{
        Vids: vids,
    })
    if err != nil {
        return nil, err
    }
    if res.GetError() != 0 {
        return nil, fmt.Errorf("MGetVideoHots error: %d, msg: %s", res.GetError(), res.GetMsg())
    }
    return res.GetData(), nil
}

// 不带缓存版本
func (i *Instance) MGetVideoHotsNc(ctx context.Context, vids []uint64) (map[uint64]*pb.VideoHotData, error) {
    res, err := i.cc.MGetVideoHotsNc(ctx, &pb.MGetVideoHotsReq{
        Vids: vids,
    })
    if err != nil {
        return nil, err
    }
    if res.GetError() != 0 {
        return nil, fmt.Errorf("MGetVideoHotsNc error: %d, msg: %s", res.GetError(), res.GetMsg())
    }
    return res.GetData(), nil
}

// 使用
hotMap, err := i.VideoInfoGrpc.MGetVideoHots(ctx, []uint64{12345, 67890})
for vid, hot := range hotMap {
    fmt.Printf("vid: %d, viewNum: %d, upNum: %d, collectNum: %d\n",
        vid, hot.GetViewNum(), hot.GetUpNum(), hot.GetCollectNum())
}
```

### 6. 批量查询视频播放量

```go
// 带缓存版本
func (i *Instance) MGetVideoViewNums(ctx context.Context, vids []uint64) (map[uint64]uint64, error) {
    res, err := i.cc.MGetVideoViewNums(ctx, &pb.MGetVideoViewNumsReq{
        Vids: vids,
    })
    if err != nil {
        return nil, err
    }
    if res.GetError() != 0 {
        return nil, fmt.Errorf("MGetVideoViewNums error: %d, msg: %s", res.GetError(), res.GetMsg())
    }
    return res.GetData(), nil
}

// 不带缓存版本
func (i *Instance) MGetVideoViewNumsNc(ctx context.Context, vids []uint64) (map[uint64]uint64, error) {
    res, err := i.cc.MGetVideoViewNumsNc(ctx, &pb.MGetVideoViewNumsReq{
        Vids: vids,
    })
    if err != nil {
        return nil, err
    }
    if res.GetError() != 0 {
        return nil, fmt.Errorf("MGetVideoViewNumsNc error: %d, msg: %s", res.GetError(), res.GetMsg())
    }
    return res.GetData(), nil
}
```

### 7. 按 UID 批量查询 UP 主信息

```go
// 带缓存版本
func (i *Instance) MGetVideoUps(ctx context.Context, uids []uint64) (map[uint64]*pb.VideoUpData, error) {
    res, err := i.cc.MGetVideoUps(ctx, &pb.MGetVideoUpsReq{
        Uids: uids,
    })
    if err != nil {
        return nil, err
    }
    if res.GetError() != 0 {
        return nil, fmt.Errorf("MGetVideoUps error: %d, msg: %s", res.GetError(), res.GetMsg())
    }
    return res.GetData(), nil
}

// 不带缓存版本
func (i *Instance) MGetVideoUpsNc(ctx context.Context, uids []uint64) (map[uint64]*pb.VideoUpData, error) {
    res, err := i.cc.MGetVideoUpsNc(ctx, &pb.MGetVideoUpsReq{
        Uids: uids,
    })
    if err != nil {
        return nil, err
    }
    if res.GetError() != 0 {
        return nil, fmt.Errorf("MGetVideoUpsNc error: %d, msg: %s", res.GetError(), res.GetMsg())
    }
    return res.GetData(), nil
}
```

### 8. 批量查询视频附属信息

```go
// 带缓存版本
func (i *Instance) MGetVideoAttachs(ctx context.Context, vids []uint64) (map[uint64]*pb.VideoAttachData, error) {
    res, err := i.cc.MGetVideoAttachs(ctx, &pb.MGetVideoAttachsReq{
        Vids: vids,
    })
    if err != nil {
        return nil, err
    }
    if res.GetError() != 0 {
        return nil, fmt.Errorf("MGetVideoAttachs error: %d, msg: %s", res.GetError(), res.GetMsg())
    }
    return res.GetData(), nil
}

// 不带缓存版本
func (i *Instance) MGetVideoAttachsNc(ctx context.Context, vids []uint64) (map[uint64]*pb.VideoAttachData, error) {
    res, err := i.cc.MGetVideoAttachsNc(ctx, &pb.MGetVideoAttachsReq{
        Vids: vids,
    })
    if err != nil {
        return nil, err
    }
    if res.GetError() != 0 {
        return nil, fmt.Errorf("MGetVideoAttachsNc error: %d, msg: %s", res.GetError(), res.GetMsg())
    }
    return res.GetData(), nil
}
```

### 9. 批量查询视频转码信息

```go
// 带缓存版本
func (i *Instance) MGetVideoTrans(ctx context.Context, vids []uint64) (map[uint64]*pb.VideoTransData, error) {
    res, err := i.cc.MGetVideoTrans(ctx, &pb.MGetVideoTransReq{
        Vids: vids,
    })
    if err != nil {
        return nil, err
    }
    if res.GetError() != 0 {
        return nil, fmt.Errorf("MGetVideoTrans error: %d, msg: %s", res.GetError(), res.GetMsg())
    }
    return res.GetData(), nil
}

// 不带缓存版本
func (i *Instance) MGetVideoTransNc(ctx context.Context, vids []uint64) (map[uint64]*pb.VideoTransData, error) {
    res, err := i.cc.MGetVideoTransNc(ctx, &pb.MGetVideoTransReq{
        Vids: vids,
    })
    if err != nil {
        return nil, err
    }
    if res.GetError() != 0 {
        return nil, fmt.Errorf("MGetVideoTransNc error: %d, msg: %s", res.GetError(), res.GetMsg())
    }
    return res.GetData(), nil
}
```

## 带缓存 vs 不带缓存使用场景

| 场景 | 推荐方法 |
|------|----------|
| 列表展示、信息流 | 带缓存（`MGetVideoInfos`、`MGetVideoDetails`） |
| 数据更新后立即读取 | 不带缓存（`MGetVideoInfosNc`、`MGetVideoDetailsNc`） |
| 管理后台实时查看 | 不带缓存 |
| 高并发热点视频 | 带缓存 |
| 数据一致性要求高 | 不带缓存 |
| 批量导出/统计 | 带缓存（减少数据库压力） |

## 注意事项

1. **响应错误处理**：所有方法的响应都包含 `Error` 和 `Msg` 字段，需要先检查 `res.GetError() != 0` 再使用数据
2. **数据可能为空**：返回的 map 中不一定包含所有请求的 vid，需要做 nil 检查
3. **实时数据**：如需读取最新数据，使用 `Nc` 后缀的方法（如 `MGetVideoDetailsNc`）
4. **proto 包路径**：`git.dz11.com/wsd/proto/gen/go/vod/srv/info`
