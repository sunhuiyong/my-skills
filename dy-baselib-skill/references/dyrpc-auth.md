# dyRPC 会员信息服务（auth）

## 概述

`auth` 是用户/会员信息查询服务，通过 dyRPC 协议访问 auth 服务。
提供按 UID 或昵称查询用户信息、批量获取用户信息、查询封禁状态等能力。

## 配置

> **配置文件定位：** 在项目中搜索 `*.toml` 或 `minerva.dyrpc` 关键字，定位现有配置文件

在配置文件中添加：

```toml
[minerva.dyrpc]
    # dyRPC 全局 etcd 配置（所有 dyRPC 服务共用，只需配置一次）
    [minerva.dyrpc.etcd]
        addrs=[
            "etcd-cpp-live1.pub.unp.oyw:24800",
            "etcd-cpp-live2.pub.unp.oyw:24801",
            "etcd-cpp-live3.pub.unp.oyw:24802",
        ]
        headerTimeout="5s"
        registerTTL="10s"
    [minerva.dyrpc.puller]
        addrs=[
            "etcd-cpp-live1.pub.unp.oyw:24800",
            "etcd-cpp-live2.pub.unp.oyw:24801",
            "etcd-cpp-live3.pub.unp.oyw:24802",
        ]

    # auth 服务配置
    [minerva.dyrpc.auth]
        groupid = 140000
        timeout = "2s"

# util.GetAvatar 头像 CDN 前缀（补全裸文件名为完整 URL，必须配置）
[url]
    avatarCdn = "https://live.dz11.com/"
```

- `groupid`：dyRPC 服务组 ID，用于服务发现
- `timeout`：请求超时时间
- `etcd`/`puller`：dyRPC 全局依赖的 etcd 注册中心配置
- `url.avatarCdn`：`util.GetAvatar` 内部读取此配置，将 auth 返回的裸文件名拼接为完整头像 CDN 地址，**缺少此项头像 URL 将为空**

## 安装依赖

auth 服务依赖两个外部包，需手动执行 `go get` 下载。

**版本号以当前项目 `go.mod` 中对应包的版本为准**，例如：

```bash
# 1. wsd/proto — auth proto 定义
grep wsd/proto go.mod
# 输出示例：git.dz11.com/wsd/proto v0.0.0-20260525030528-38e099bd0297
go get git.dz11.com/wsd/proto@<上面查到的版本>

# 2. minerva-contrib — util.GetAvatar 头像地址补全
grep minerva-contrib go.mod
# 输出示例：git.dz11.com/vega/minerva-contrib v1.8.9
go get git.dz11.com/vega/minerva-contrib@<上面查到的版本>
```

如果项目使用 vendor 模式，还需同步到 vendor 目录：

```bash
go mod vendor
```

## 初始化

> **路径自动识别：** 在当前项目中搜索包含 `dyrpc.Invoker` 调用的 Go 包，即为 dyRPC 客户端所在目录。

```go
package auth

import (
    "context"
    "sync"

    "git.dz11.com/vega/minerva-contrib/util"
    "git.dz11.com/vega/minerva/client/dyrpc"
    "git.dz11.com/vega/minerva/client/dyrpc/client"
    "git.dz11.com/vega/minerva/log"
    "git.dz11.com/wsd/proto/gen/go/cpp/dy/auth"
    "git.dz11.com/wsd/proto/gen/go/cpp/dy/authmsg"
    "go.uber.org/zap"
    "google.golang.org/protobuf/proto"
)

// UserMask 字段掩码，按需组合，避免拉取全量字段
var UserMask = map[string]uint64{
    "uid":         1,          // 用户 ID
    "nn":          2,          // nickname 昵称
    "un":          4,          // username
    "gid":         8,          // group_id
    "orm":         16,         // own_room 是否主播
    "em":          32,         // email 邮箱
    "ems":         64,         // email_status 邮箱是否验证
    "po":          128,        // phone 手机号码
    "pos":         256,        // phone_status 手机号码是否验证
    "it":          512,        // ident_type 实名认证类型
    "its":         1024,       // ident_status 实名认证状态
    "sex":         2048,       // sex 性别
    "icon":        4096,       // icon 头像
    "rip":         8192,       // reg_ip 注册 IP
    "rsrc":        16384,      // reg_src 注册来源
    "rt":          32768,      // reg_time 注册时间
    "cid":         65536,      // cps_id 联合运营
    "qq":          131072,     // QQ 号
    "p":           262144,     // province 省份
    "c":           524288,     // city 城市
    "n":           1048576,    // nation 国家
    "update_time": 2097152,    // 记录更新时间
    "lip":         4194304,    // last_login_ip 上次登录 IP
    "lit":         8388608,    // last_login_time 上次登录时间
    "aet":         16777216,   // active_end_time
    "b":           33554432,   // birthday 生日
    "kw":          67108864,   // seo_title
    "pl":          268435456,  // place 常出没地
    "sg":          536870912,  // signature 签名
    "sits":        2147483648, // simpleIdentStatus 普通二要素认证
}

type Instance struct {
    client *dyrpc.Client
}

func NewInstance() *Instance {
    return &Instance{
        // dyrpc.Invoker 的参数对应配置中 [minerva.dyrpc.auth]
        client: dyrpc.Invoker("auth"),
    }
}

// MGetUserInfos 批量获取用户信息（按 UID），内部自动去重，按 20 个一批并发请求
// icon 字段通过 util.GetAvatar 补全为完整 CDN 地址
func (ins *Instance) MGetUserInfos(ctx context.Context, uids []uint64) (res map[uint64]*authmsg.GetMemberCustomResp) {
    res = make(map[uint64]*authmsg.GetMemberCustomResp)

    uidCount := len(uids)
    if uidCount <= 0 || uidCount > 300 {
        log.L(ctx).Warn("dyrpc[auth]: MGetUserInfos params error[1]", zap.Any("uids", uids))
        return
    }

    // 去重
    uidsUnique := util.ArrayUniqueUint64(uids)
    if len(uidsUnique) <= 0 {
        log.L(ctx).Warn("dyrpc[auth]: MGetUserInfos params error[2]", zap.Any("uids", uids))
        return
    }

    mu := sync.Mutex{}
    wg := sync.WaitGroup{}
    maxLength := 20 // 每批最多 20 个 UID

    for length := 0; length < len(uidsUnique); length += maxLength {
        lens := length
        add := len(uidsUnique) - lens
        if add > maxLength {
            add = maxLength
        }
        batch := uidsUnique[lens : lens+add]

        wg.Add(1)
        go func(batch []uint64) {
            defer wg.Done()

            memberList := make([]*authmsg.GetMemberInfoSimpleReq, 0, len(batch))
            for _, uid := range batch {
                memberList = append(memberList, &authmsg.GetMemberInfoSimpleReq{
                    Uid: proto.Uint32(uint32(uid)),
                })
            }

            req := &authmsg.BatchGetMemberCustomReq{
                UserInfoMask: proto.Uint64(
                    UserMask["uid"] + UserMask["nn"] + UserMask["icon"] +
                        UserMask["sex"] + UserMask["b"] + UserMask["pos"] +
                        UserMask["po"] + UserMask["rt"] + UserMask["its"] + UserMask["sits"],
                ),
                GetMemberDetailReqVec: memberList,
            }
            resT := &authmsg.BatchGetMemberCustomResp{}
            rpcCtx := &client.ClientContext{Context: ctx}
            clientObj := auth.NewAuthClientExt(ins.client.Meta())

            if err := clientObj.BatchGetMemberCustom(rpcCtx, req, resT, nil); err != nil {
                log.L(ctx).Error("dyrpc.auth.MGetUserInfos.failed", zap.Any("error", err), zap.Any("req", req))
                return
            }

            // 以 RPC 返回结果建立临时 map
            userInfoTMap := make(map[uint64]*authmsg.GetMemberCustomResp, len(resT.GetGetMemberCustomResVec()))
            for _, v := range resT.GetGetMemberCustomResVec() {
                userInfoTMap[uint64(v.GetUid())] = v
            }

            mu.Lock()
            for _, uid := range batch {
                res[uid] = &authmsg.GetMemberCustomResp{} // 保证所有请求 UID 都有返回
                if info, ok := userInfoTMap[uid]; ok {
                    // 补全 icon 为完整 CDN 地址
                    info.Icon = proto.String(util.GetAvatar(info.GetIcon()))
                    res[uid] = info
                }
            }
            mu.Unlock()
        }(batch)
    }

    wg.Wait()
    return
}
```

**关键点：**
- `dyrpc.Invoker("auth")` 对应 TOML 配置中的 `[minerva.dyrpc.auth]`
- `auth.NewAuthClientExt(ins.client.Meta())` 在每个 goroutine 内创建，线程安全
- `util.GetAvatar` 来自 `git.dz11.com/vega/minerva-contrib/util`，将裸文件名补全为完整 CDN URL
- `UserMask` 按需组合，避免拉取全量字段；默认包含 uid、nn、icon、sex、b、pos、po、rt、its、sits
- 每个请求的 UID 在结果 map 中都有对应 key（未找到时值为空结构体），调用方无需判断 key 是否存在

## 依赖注入

> **检测项目依赖注入方式：** 搜索项目中是否存在 `wire.go` 或 `wire_gen.go` 文件。

### 方式一：使用 Wire

在 dyRPC 客户端目录下的 `ProviderSet`（通常为同级的聚合文件，包含 `wire.NewSet`）中注册：

```go
var ProviderSet = wire.NewSet(
    auth.NewInstance,
    // ... 其他 dyRPC 实例
)
```

在服务层的 `Options` 结构体中引用：

```go
type Options struct {
    AuthDyrpc *auth.Instance
    // ... 其他字段
}
```

### 方式二：不使用 Wire

参考项目现有客户端的初始化方式即可。

## 可用方法

| 方法 | 说明 | 参数 |
|------|------|------|
| `MGetUserInfos` | 批量获取用户信息（按 UID） | uids（≤ 300），自动去重，内部按 20 个一批并发 |

## 调用示例

### 1. 批量获取用户信息（按 UID）

```go
// 场景：批量查询用户昵称、头像等信息
uids := []uint64{12345, 67890, 11111}
userInfoMap := i.AuthDyrpc.MGetUserInfos(ctx, uids)
// 返回 map[uint64]*authmsg.GetMemberCustomResp

for uid, info := range userInfoMap {
    nickname := info.GetNickname()
    icon := info.GetIcon()
    sex := info.GetSex()
    // ...
}
```

**注意事项：**
- 单次最多 300 个 UID
- 内部自动去重，按 20 个一批并发请求
- 默认请求字段掩码包含：uid、nn、icon、sex、b、pos、po、rt、its、sits

## dyRPC 调用模式

```go
// 通用 dyRPC 调用模式：
// 1. 构造 req（proto 消息）
// 2. 创建 clientObj
// 3. 调用方法
// 4. 检查 errCode

req := &authmsg.SomeReq{ /* ... */ }
res := &authmsg.SomeResp{}

clientObj := auth.NewAuthClientExt(ins.client.Meta())
err := clientObj.SomeMethod(&client.ClientContext{Context: ctx}, req, res, nil)

if err != nil {
    // RPC 网络错误
    return err
}
if res.GetErrCode() != 0 {
    // 业务错误码
    return errors.New("business error")
}
```

## 注意事项

1. **errCode 双层检查**：dyRPC 调用需要检查两层错误 — 网络层 `err` 和业务层 `res.GetErrCode()`
2. **掩码按需设置**：`UserInfoMask` 字段掩码应只请求业务需要的字段，避免拉取全量
3. **并发分片**：`MGetUserInfos` 内部按 20 个一批并发，总量限制 300
4. **proto 引用**：
   - Client: `git.dz11.com/wsd/proto/gen/go/cpp/dy/auth`
   - Message: `git.dz11.com/wsd/proto/gen/go/cpp/dy/authmsg`
