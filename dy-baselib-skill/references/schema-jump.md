# 移动端 Schema 跳转接口

## 概述

斗鱼 App 使用统一的 Schema 协议进行页面间跳转，前缀为 `douyuapp://`，遵循 Host 模式。
后端服务在推送、消息、活动配置等场景下需要构造 Schema URL 下发给客户端。

## 规则

1. 字段命名：首字母小写 + 驼峰，可搭配数字和简写（如 `rid`）
   - 正确：`room`, `liveRoom`, `rid`
   - 错误：`room_id`, `isvertical`
2. Schema 前缀：`douyuapp://`
3. Host 模式：`douyuapp://<host>?<params>`
4. 布尔状态统一用 `0` / `1`
5. 含特殊字符的参数值需 URL encode

---

## Schema 列表

### room — 跳转直播间

| 参数 | 类型 | 说明 | 必填 | 备注 |
|------|------|------|------|------|
| liveType | int(0~2) | 直播间类型 | 是 | 0=横屏, 1=竖屏, 2=音频 |
| rid | string | 房间 id | 是 | |
| roomSrc | string | 直播间封面 url | 否 | 需 encode |
| tpl | string | 模板化开关配置 | 否 | |
| mid | string | 模板 id | 否 | |
| vid | string | 前贴视频信息（打点用，未加密） | 否 | |
| hashId | string | 前贴视频信息（拉流用，加密） | 否 | |
| hostUid | string | 语音直播间主持位置标识 | 否 | |
| selectTab | string | 横屏直播间跳转指定 tab | 否 | 新直播间仅支持 tabType，仅热议 tab |
| selectTabId | int | 新直播间跳转指定 tab | 否 | |
| aggr | string | 聚合直播间参数 | 否 | lol=lol模板聚合房间 |
| source | string | 跳转来源（打点用） | 否 | 由产品定义 |
| cid2 | string | 二级分区 | 否 | |
| ext | map | 额外参数 | 否 | value 需 encode，否则 iOS14+ 无法解析 |
| mirrorType | int | 镜像房间类型 | 否 | 1=识别类型, 2=人工类型 |
| mirrorCid2 | string | 镜像分区的 cid2 信息 | 否 | |
| uesource | string | 进房来源（弹幕消息展示） | 否 | 读取维纳斯配置 |

**ext 内部参数：**

| 参数 | 类型 | 说明 | 必填 | 备注 |
|------|------|------|------|------|
| openType | int | 进房后打开类型 | 否 | 1=半屏H5, 2=分享面板, 3=RN面板 |
| webUrl | string | 半屏 H5 地址 | 否 | |
| screen | string | RN 模块名 | 否 | |
| rnProps | string | RN 参数 json（需转义） | 否 | |
| rnActivityInfo | string | RN 活动透传数据 json（需转义） | 否 | 调用 DYRNFramework_InfoCenter.postInfo 透传 |
| shareSource | int | 分享来源 | 否 | |
| officialSupportType | int | 官方扶持类型 | 否 | 1=官方流量, 2=曝光卡, >3=后续扩展 |

**示例：**
```
douyuapp://room?liveType=0&mid=61&rid=77610431&roomSrc=https%3A%2F%2Frpiclive.dz11.com%2Fdefault2.jpg%2Fdy1&tpl=1ffffff7
```

---

### h5 — 跳转 H5 页面

| 参数 | 类型 | 说明 | 必填 | 备注 |
|------|------|------|------|------|
| url | string | 目标 URL | 是 | 需 encode |
| title | string | 页面标题 | 否 | 需 encode，为空则读取页面 title |
| share | 0/1 | 是否支持分享 | 否 | 默认 0 |
| iosJumpStyle | 0/1 | push(1) / present(0) 跳转 | 否 | 默认 0，仅 iOS |
| canDragBack | 0/1 | 是否支持右滑返回 | 否 | 默认 1，仅 iOS |
| isHalf | 0/1 | 是否半屏打开 | 否 | 仅在直播间生效 |
| showClose | 0/1 | 是否强制展示关闭按钮 | 否 | 默认 0 |

**URL 内嵌参数（随 H5 URL 一起转义）：**

| 参数 | 说明 | 备注 |
|------|------|------|
| ifl | 是否隐藏导航栏 | 默认不隐藏 |
| from_channel | 导航栏是否展示频道样式 | 默认不展示 |
| dyAllowSwipeBack | 当前 H5 是否支持右滑返回 | 默认 1，仅 iOS |

**示例：**
```
douyuapp://h5?url=https%3a%2f%2fwww.douyu.com&iosJumpStyle=1&canDragBack=0&showClose=0
```

---

### login — 跳转登录

无参数。

```
douyuapp://login
```

---

### pay — 跳转支付

无参数。

```
douyuapp://pay
```

---

### charge — 跳转充值

无参数。

```
douyuapp://charge
```

---

### recodeVideo — 拍摄

无参数。

```
douyuapp://recodeVideo
```

---

### listCateTwo — 二级分区列表

| 参数 | 类型 | 说明 | 必填 | 备注 |
|------|------|------|------|------|
| cate2Id | string | 二级分区 id | 是 | |
| cate2Name | string | 二级分类名称 | 否 | 建议传，需 encode |
| vertical | 0/1 | 是否颜值分区 | 否 | 不传则客户端判断 |
| tabId | int | 定位到目标组件 id | 否 | |
| isfun | 0/1 | 是否娱乐推荐页 | 否 | 0=非娱乐推荐页, 1=娱乐推荐页 |

```
douyuapp://listCateTwo?cate2Id=1&cate2Name=%e8%8b%b1%e9%9b%84%e8%81%94%e7%9b%9f&tabId=20
```

---

### theme — 主题落地页

| 参数 | 类型 | 说明 | 必填 | 备注 |
|------|------|------|------|------|
| rid | int | 房间 ID | 是 | |
| tid | int | 主题 ID | 是 | |
| type | int | 主题类型 | 是 | 1=纯直播, 2=纯视频, 3=直播+视频 |
| source | int | 来源 | 否 | 1=落地页, 2=猜你喜欢, 3=H5, 4=分区, 5=今日必看 |

```
douyuapp://theme?rid=373944&tid=1&type=1
```

---

### audiofriend — 音频交友

| 参数 | 类型 | 说明 | 必填 | 备注 |
|------|------|------|------|------|
| subType | string | 子业务类型 | 是 | |
| expressId | string | 表白 ID | 否 | 表白墙场景使用 |
| refuseTime | int | 过期时间 | 否 | 表白墙场景，判断是否过期 30min |
| rid | string | 房间 ID | 否 | |

```
douyuapp://audiofriend?subType=wakeup_main
douyuapp://audiofriend?subType=express_disapprove&expressId=1&refuseTime=1675994400&rid=199
```

---

### DouyuYuba 开头 — 鱼吧跳转

规则：优先匹配其他 host，如果都匹配不上，就判断 host 是否以 `DouyuYuba` 开头，如果是，就将 url 透传到北京鱼吧模块。

```
douyuapp://DouyuYuba/showGameEvaluationPage?groupID=groupID&gameID=gameID&gameName=gameName
```

---

### videoAuthor — 视频 UP 主主页

| 参数 | 类型 | 说明 | 必填 | 备注 |
|------|------|------|------|------|
| upId | string | UP 主 hashId | 是 | |
| nickName | string | UP 主昵称 | 是 | 需 encode |
| selectTab | string | 定位 tab | 否 | -2=合集 tab |

```
douyuapp://videoAuthor?upId=fb323ajk32&nickName=%e8%8b%b1%e9%9b%84%e8%81%94%e7%9b%9f
```

---

### userCenter — 个人中心

| 参数 | 类型 | 说明 | 必填 |
|------|------|------|------|
| page | string | 个人中心类型 | 是 |
| needToken | 0/1 | 是否需要登录 | 是 |

**page 可选值：**

| page 值 | 说明 | 备注 |
|----------|------|------|
| custom | 客服插件 | |
| exchangeCenter | cdkey 兑换 | 仅 Android |
| history | 观看历史 | |
| gameCenter | 游戏中心 | |
| playHall | 陪玩 | |
| flowSetting | 流量设置 | |
| settings | 设置 | |
| personality | 皮肤列表页 | |
| freeFlow | 免流量特权中心 | |
| anchor | 主播相关 | |
| anchorNovel | 主播小说 | |
| openLive | 申请主播 | |
| captor | 打开 DYRNBarragePublicJudge | |
| cardCollection | 集卡活动 H5 | 仅 Android |
| rankList | 排行榜 | |
| download | 下载 | |
| dyGame | RN Android 游戏中心 | |
| roomManager | 房管 H5 | |
| liveAcademy | DYRNBroadcastAcademy | |
| noble | 我的贵族 | |
| task | 我的任务 | |
| mySpace | 个人中心 | |
| dyShopping | 打开 RN DYRNShopRecord | |
| superR | 客服 | |
| TXGameBlind | 腾讯账号绑定 H5 | |
| upMaster | up 主创作中心 | |
| videoDownload | 视频下载 | |
| message | 跳转 IM | |
| toMyYuba | 跳转我的鱼吧 | |
| toLiveNotice | 跳转直播预告 | |
| toExcitingMoments | 跳转我的精彩时刻 | |
| appIcon | App 换 icon | |

```
douyuapp://userCenter?page=settings&needToken=1
```

---

### welcomeTo — 个人中心 WebView 跳转

| 参数 | 类型 | 说明 | 必填 |
|------|------|------|------|
| id | string | id 参数 | 是 |
| needToken | 0/1 | 是否需要登录 | 是 |

```
douyuapp://welcomeTo?id=108&needToken=1
```

---

### qie — 跳转企鹅直播

| 参数 | 类型 | 说明 | 必填 | 备注 |
|------|------|------|------|------|
| name | string | 房间名称 | 否 | 需 encode |
| nickName | string | 直播昵称 | 否 | 需 encode |
| roomSrc | string | 房间 ID | 是 | 移动端拼接 URL |
| roomCover | string | 房间封面 | 否 | 需 encode |

```
douyuapp://qie?name=xxxx&roomSrc=xxx&roomCover=xxxx
```

---

### video — 视频播放页

**必传字段：**

| 参数 | 类型 | 说明 | 必填 | 备注 |
|------|------|------|------|------|
| vid | string | 视频 hashId | 是 | 注意用 hashId，vid 不能对外暴露 |
| vt | int | 视频类型 | 是 | 1=竖屏视频 |
| cv | string | 视频封面 | 是 | |

**可选字段：**

| 参数 | 类型 | 说明 | 必填 | 备注 |
|------|------|------|------|------|
| sourceType | int | 渠道类型 | 否 | 1=稍后再看, 2=收藏夹公开 |
| oid | string | 合集 id | 否 | |
| coid | string | 收藏夹 id | 否 | |
| coName | string | 收藏夹名称 | 否 | |
| st | int | 起始播放时间（秒） | 否 | |
| nvr | int | 是否用新直播间视频页打开 | 否 | 1=是 |

```
douyuapp://video?vid=xxxx&vt=xxx&cv=xxxx
douyuapp://video?vid=xxxx&vt=xxx&cv=xxxx&oid=xxxx&sourceType=xxx&coid=xxx&coName=xxx&st=xxx
```

---

### myVideoCollect — 我的视频收藏

| 参数 | 类型 | 说明 | 必填 | 备注 |
|------|------|------|------|------|
| tab | int | 默认选中 tab | 否 | 0=视频 tab, 1=精选集 tab |

```
douyuapp://myVideoCollect?tab=0
```

---

### vodOmnibus — 视频精选集

| 参数 | 类型 | 说明 | 必填 |
|------|------|------|------|
| oid | string | 精选集 id | 是 |
| tabId | int | 目标 Tab id | 否 |

```
douyuapp://vodOmnibus?oid=xxx&tabId=xx
```

---

### findGame — 找游戏落地页

无参数。

```
douyuapp://findGame
```

---

### vodTag — 视频标签页

| 参数 | 类型 | 说明 | 必填 | 备注 |
|------|------|------|------|------|
| tag2Id | string | 标签二级分类 id | 否 | |
| tagId | string | 标签 id | 是 | 跳转二级标签页则与 tag2id 相同 |
| tagName | string | 标签名 | 是 | 标签落地页标题 |
| tagLevel | int | 标签等级 | 是 | 2=二级标签, 3=三级标签 |
| isTag2 | int | 是否二级标签 | 是 | 1=是, 0=否 |

```
douyuapp://vodTag?tag2Id=475&tagId=2287&tagName=xx&tagLevel=3&isTag2=0
```

---

### GameSale — 限时优惠列表

无参数。

```
douyuapp://GameSale
```

---

### ~~HotTopic — 热议话题列表（7960 已下线）~~

无参数。已下线。

---

### DouyuMiniGame/opengamehall — 跳转游戏大厅

| 参数 | 类型 | 说明 | 必填 |
|------|------|------|------|
| source | int | 跳转来源 | 否 |

```
douyuapp://DouyuMiniGame/opengamehall?source=1
```

---

### vodCate — 视频二级分类页

| 参数 | 类型 | 说明 | 必填 |
|------|------|------|------|
| vodCateId | string | 视频分类 id | 是 |
| vodSubCateId | string | 视频二级分类 id | 是 |
| vodCateName | string | 视频分类名称 | 是 |

```
douyuapp://vodCate?vodCateId=XX&vodSubCateId=XX&vodCateName=XX
```

---

### videoLaterList — 稍后再看视频列表

无参数。

```
douyuapp://videoLaterList
```

---

### videoRecorder — 视频上传

| 参数 | 类型 | 说明 | 必填 | 备注 |
|------|------|------|------|------|
| topicId | string | 视频上传话题 id | 否 | |
| topicName | string | 视频上传话题名 | 否 | 需 encode |

```
douyuapp://videoRecorder?topicId=11&topicName=11
```

---

### videoContentMgr — 视频内容管理

无参数。

```
douyuapp://videoContentMgr
```

---

### videoLoopMgr — 视频轮播管理

无参数。

```
douyuapp://videoLoopMgr
```

---

### videoMgr — 我的视频

无参数。

```
douyuapp://videoMgr
```

---

### videoUpAuthor — up 主认证

无参数。

```
douyuapp://videoUpAuthor
```

---

### rn — RN 页面跳转

| 参数 | 类型 | 说明 | 必填 | 备注 |
|------|------|------|------|------|
| screen | string | RN 页面名 | 是 | |
| * | any | 业务参数 | 否 | 直接透传给目标 RN 页面 |

**打开频道主界面：**

```
douyuapp://rn?screen=DYRNChannel.ChannelList&channelId=11&source=1
```

**打开频道主界面同时打开二级频道：**

| 参数 | 说明 |
|------|------|
| channelId | 一级频道 id，必传 |
| source | 页面来源 |
| secondChannelId | 二级频道 id，可选 |
| secondChannelType | 二级频道类型（1=聊天, 2=帖子, 3=语音） |
| secondChannelName | 二级频道名称，需 UrlEncode |
| anchorSpeakSeqId | 主播在聊消息 seqId |

```
douyuapp://rn?screen=DYRNChannel.ChannelList&channelId=11&source=1&secondChannelId=22&secondChannelType=1&secondChannelName=子频道&anchorSpeakSeqId=1
```

**source 可选值：** 1=直播间热议tab下频道入口, 2=关注tab未开播卡片, 3=搜索未开播状态用户卡片, 4=频道左侧关注的频道, 5=webm专题页跳转, 6=搜索关键词直达, 7=App内横幅push

**其他示例：**
```
douyuapp://rn?screen=DYRNPersonalCenter.PersonalInfo
```

---

### homeTab — 首页 Tab 切换

| 参数 | 类型 | 说明 | 必填 |
|------|------|------|------|
| tabIndex | string | Tab 类型 | 否 |

**tabIndex 可选值：** `live`(首页)、`dynamic`(动态)、`chat`(聊天)、`my`(我的)、~~`video`(推荐-视频，已下线)~~、~~`bbs`(推荐-社区，已下线)~~、~~`bigevent`(推荐-大事件，已下线)~~

> 注意：H5 调用此桥接时，不要先调用 exit 桥接方法，此桥接方法内部会关闭网页。如果先调用了 exit，会导致首页 tabbar 消失。

```
douyuapp://homeTab?tabIndex=video
```

---

### voiceChat — 开黑大厅

无参数。

```
douyuapp://voiceChat
```

---

### yubaTab — 鱼吧推荐

| 参数 | 类型 | 说明 | 必填 | 备注 |
|------|------|------|------|------|
| tabId | int | Tab 类型 | 否 | 0=动态, 1=推荐(默认), 2=找吧, 3=赛事, 4=社区, 5=圣诞节 |

```
douyuapp://yubaTab?tabId=0
```

---

### gameCenter — 手游中心

无参数。

```
douyuapp://gameCenter
```

---

### category — 分类定制页

无参数。

```
douyuapp://category
```

---

### search — 搜索页

| 参数 | 类型 | 说明 | 必填 |
|------|------|------|------|
| fromCateID | string | 来源分区 id | 否 |

```
douyuapp://search?fromCateID=108
```

---

### scan — 扫一扫

| 参数 | 类型 | 说明 | 必填 | 备注 |
|------|------|------|------|------|
| authCode | string | 授权码 | 否 | 有则跳授权登录 |

```
douyuapp://scan
douyuapp://scan?authCode=2222222222222
```

---

### videoAll — 全部视频页

无参数。

```
douyuapp://videoAll
```

---

### Yule — 娱乐 tab

| 参数 | 类型 | 说明 | 必填 |
|------|------|------|------|
| tabIndex | int | tab 索引 | 否 |

```
douyuapp://Yule?tabIndex=2
```

---

### attentionTab — 关注 Tab

无参数。

```
douyuapp://attentionTab
```

---

### userCenterTab — 个人中心 Tab

无参数。

```
douyuapp://userCenterTab
```

---

### rank — 视频排行榜页面

| 参数 | 类型 | 说明 | 必填 |
|------|------|------|------|
| tagId | string | 标签 Id | 否 |

```
douyuapp://rank?tagId=
```

---

### tailCate — 长尾分区

| 参数 | 类型 | 说明 | 必填 | 备注 |
|------|------|------|------|------|
| cate2Id | string | 分区 id | 是 | |
| type | string | 跳转指定类型 | 否 | 多个相同 type 取第一个 |
| actTips | string | 活动文案 | 否 | 需 encode |

```
douyuapp://tailCate?cate2Id=1&type=3&actTips=%e8%a7%82%e7%9c%8b%e4%b8%8b%e9%9d%a2%e4%bb%bb%e6%84%8f%e7%9b%b4%e6%92%ad%e9%97%b4
```

---

### gameCenterDetail — 手游中心游戏详情页

| 参数 | 类型 | 说明 | 必填 |
|------|------|------|------|
| iosAppId | string | iOS 应用 appId | 是 |
| androidAppId | string | Android appId | 是 |
| chanId | string | Android 渠道 id | 是 |

```
douyuapp://gameCenterDetail?iosAppId=aaaa&androidAppId=xxxx&chanId=999
```

---

### destinyPerson — 意中人弹窗推荐列表

无参数。

```
douyuapp://destinyPerson
```

---

### gameCircle — 游戏社区广场-指定圈子列表

| 参数 | 类型 | 说明 | 必填 |
|------|------|------|------|
| gId | string | 游戏圈 id | 是 |
| gName | string | 游戏圈名字 | 是 |

```
douyuapp://gameCircle?gName=aaaa&gId=13
```

---

### ~~myCircle — 游戏社区广场-我的圈子列表（7960 已下线）~~

无参数。已下线。

---

### ~~gameRankList — 游戏社区广场-全部榜单列表（7960 已下线）~~

| 参数 | 类型 | 说明 | 必填 |
|------|------|------|------|
| rankListId | string | 榜单 id | 否 |

已下线。

---

### accountSecurity — 账号与安全页面

无参数。

```
douyuapp://accountSecurity
```

---

### phoneBinde — 手机号绑定

无参数。

```
douyuapp://phoneBinde
```

---

### h5ListCateTwo — H5 类型二级分类列表页

| 参数 | 类型 | 说明 | 必填 | 备注 |
|------|------|------|------|------|
| url | string | H5 二级分区 URL | 是 | 需 encode |
| title | string | 二级分区标题 | 是 | 需 encode |

```
douyuapp://h5ListCateTwo?title=%E6%88%B7%E5%A4%96&url=https%3a%2f%2fwww.douyu.com
```

---

### ~~roomQA — 直播问答相似问题落地列表页面（已下线）~~

| 参数 | 类型 | 说明 | 必填 |
|------|------|------|------|
| issueID | string | 相似问题 ID | 是 |

已下线。

---

### vodSpec — 沉浸式视频播放页

| 参数 | 类型 | 说明 | 必填 | 备注 |
|------|------|------|------|------|
| sid | int | 专题 ID | 否 | 默认用 sid 获取数据 |
| vid | string | 视频 id | 否 | |
| mode | int | 页面展示形式 | 否 | 0=根据 sid 获取(默认), 1=根据 vid 获取 |
| source | int | 获取来源 | 否 | 1=游戏社区大数据推荐, 2=长尾分区直播tab, 3=长尾分区综合tab, 4=首页推荐tab |

```
douyuapp://vodSpec?vid=1&source=1&mode=1
```

---

### appStore — 跳转应用商店

无参数。

```
douyuapp://appStore
```

---

### vodTopic — 视频话题页

| 参数 | 类型 | 说明 | 必填 |
|------|------|------|------|
| topicId | string | 话题 id | 是 |

```
douyuapp://vodTopic?topicId=XXX
```

---

### gameCateRoomList — 英雄直播间列表

| 参数 | 类型 | 说明 | 必填 | 备注 |
|------|------|------|------|------|
| cate2Id | string | 二级分区 id | 是 | |
| id | string | 英雄 id | 是 | |
| name | string | 英雄名字 | 是 | 需 encode |
| type | int | 游戏类型 | 是 | 1=王者荣耀, 2=新游中心, 3=刺激战场, 4=英雄联盟, 5=绝地求生 |

```
douyuapp://gameCateRoomList?id=316&cate2Id=1920&name=%E4%B9%9D%E5%B0%BE%E5%A6%96%E7%8B%90&type=6
```

---

### featureVideo — 精选集页面

| 参数 | 类型 | 说明 | 必填 |
|------|------|------|------|
| id | string | 精选集 id | 是 |
| vid | string | 视频 id | 否 |

```
douyuapp://featureVideo?id=100&vid=xxxx
```

---

### openLive — 跳转开播准备页

| 参数 | 类型 | 说明 | 必填 | 备注 |
|------|------|------|------|------|
| jumpType | int | 开播类型 | 是 | 0=默认, 1=摄像横屏, 2=摄像竖屏, 3=手游, 4=语音 |
| cid1 | string | 一级分区 id | 否 | |
| cname1 | string | 一级分区名称 | 否 | |
| cid2 | string | 二级分区 id | 否 | |
| cname2 | string | 二级分区名称 | 否 | |
| cid3 | string | 三级分区 id | 否 | |
| cname3 | string | 三级分区名称 | 否 | |
| finishSource | string | 开播后是否关闭来源页面 | 否 | 1=关闭, 非1=不关闭(默认) |
| action | string | 打开预览页后操作 | 否 | share=打开分享弹窗(7.9.9.9支持) |

> 名称和 id 需同时传，缺一视为都没有。jumpType=0 走默认流程，不读分区配置；jumpType=1234 走一键开播流程。

```
douyuapp://openLive?jumpType=2
```

---

### anchorLiveSettings — 跳转直播设置

| 参数 | 类型 | 说明 | 必填 | 备注 |
|------|------|------|------|------|
| page | string | 模块 id | 是 | liveSettings |
| source | string | 来源 | 是 | 0=手游, 1=音频直播, 2=摄像直播, 3=主播中心 |

```
douyuapp://anchorLiveSettings?page=liveSettings&source=3
```

---

### channelChat — 聊天子频道

| 参数 | 类型 | 说明 | 必填 | 备注 |
|------|------|------|------|------|
| firstChannelId | string | 一级频道 id | 是 | |
| secondChannelId | string | 二级频道 id | 是 | |
| name | string | 标题名称 | 否 | |
| anchorSpeakSeq | int | 主播发言消息 seq | 否 | |
| source | int | 来源 | 是 | 1=主频道列表, 2=悬浮球, 3=系统栏消息 |
| singlePage | int | 是否打开独立聊天子频道页面 | 否 | 1=打开独立页面, 0=经过RN页面跳转 |

```
douyuapp://channelChat?firstChannelId=1&secondChannelId=2&source=1
```

---

### voiceChannel — 语音子频道页面

| 参数 | 类型 | 说明 | 必填 |
|------|------|------|------|
| firstChannelId | string | 一级频道 id | 是 |
| secondChannelId | string | 二级频道 id | 是 |
| source | int | 来源 | 是 |

```
douyuapp://voiceChannel?firstChannelId=1&secondChannelId=2&source=3
```

---

### DouyuYuba/showPostChannelPage — 帖子子频道页面

| 参数 | 类型 | 说明 | 必填 |
|------|------|------|------|
| channelID | string | 一级频道 id | 是 |
| postChannelID | string | 二级频道 id | 是 |
| source | int | 来源 | 否 |
| postChannelName | string | 帖子名称 | 是 |

```
douyuapp://DouyuYuba/showPostChannelPage?channelID=id&postChannelID=id&source=source&postChannelName=name
```

---

### channelTopicList — 频道话题列表页面

| 参数 | 类型 | 说明 | 必填 | 备注 |
|------|------|------|------|------|
| source | int | 来源 | 是 | 1=首页热议话题卡片, 2=频道主界面一级频道列表上方入口 |

```
douyuapp://channelTopicList?source=1
```

---

### channelDiscovery — 频道发现页

| 参数 | 类型 | 说明 | 必填 | 备注 |
|------|------|------|------|------|
| fromPeiwan | int | 来源 | 否 | 1=来自陪玩, 0=来自频道 |

```
douyuapp://channelDiscovery?fromPeiwan=1
```

---

### heartRate — 心率检测页面

无参数。

```
douyuapp://heartRate
```

---

### videoCateList — 分区视频列表页

| 参数 | 类型 | 说明 | 必填 |
|------|------|------|------|
| tabId | string | 视频 tab id | 是 |
| cateId | string | 二级分区 id | 是 |

```
douyuapp://videoCateList?tabId=1820&cateId=181
```

---

### ~~ybCateList — 分区鱼吧帖子列表页（7960 已下线）~~

| 参数 | 类型 | 说明 | 必填 |
|------|------|------|------|
| tabId | string | 视频 tab id | 是 |
| cateId | string | 二级分区 id | 是 |

已下线。

---

### heroList — 英雄详情页面

| 参数 | 类型 | 说明 | 必填 | 备注 |
|------|------|------|------|------|
| heroId | string | 英雄 id | 是 | 分路英雄用逗号隔开 |
| heroName | string | 英雄名 | 是 | 需 encode，分路英雄用逗号隔开 |
| avctor | string | 英雄头像 | 否 | 分路英雄需要，需 encode，用逗号隔开 |
| cateId | string | 分区 id | 是 | |
| tabId | string | 长尾 tabId | 是 | |
| columnId | string | 三级标签 | 是 | |

```
douyuapp://heroList?heroId=282&heroName=%E6%9D%8E%E4%BF%A1&cateId=181&tabId=8955&columnId=999999
```

---

### radar — 雷达页面

| 参数 | 类型 | 说明 | 必填 |
|------|------|------|------|
| cid2 | string | 二级分区 id | 是 |
| title | string | 标题 | 否 |

```
douyuapp://radar?cid2=181&title=雷达
```

---

### anchorTheme — 主播主题页

| 参数 | 类型 | 说明 | 必填 | 备注 |
|------|------|------|------|------|
| id | string | 主播主题 id | 是 | |
| urlSource | string | 来源 | 否 | 1=首页冷启动, 2=分区列表冷启动, 3=其他 |

```
douyuapp://anchorTheme?id=181&urlSource=1
```

---

### slideRecommend — 右滑看单页面

| 参数 | 类型 | 说明 | 必填 |
|------|------|------|------|
| id | string | 页面 id | 是 |
| source | string | 来源 | 否 |
| needToken | int | 是否需要登录 | 否 |

```
douyuapp://slideRecommend?id=2&needToken=1
```

---

### idCardAuth — 身份证信息上传绑定

无参数。

```
douyuapp://idCardAuth
```

---

### skinCate — 皮肤列表详情

| 参数 | 类型 | 说明 | 必填 |
|------|------|------|------|
| name | string | 列表名称 | 是 |
| cid | string | 列表 id | 是 |

```
douyuapp://skinCate?name=***&cid=***
```

---

### skinDetail — 皮肤详情

| 参数 | 类型 | 说明 | 必填 | 备注 |
|------|------|------|------|------|
| skinId | string | 皮肤 id | 是 | -100=官方默认皮肤 |
| skinName | string | 皮肤名称 | 是 | |

```
douyuapp://skinDetail?skinName=***&skinId=***
```

---

### IdentInput — 实名认证输入页

| 参数 | 类型 | 说明 | 必填 | 备注 |
|------|------|------|------|------|
| mode | string | 认证模式 | 否 | youngMode=青少年模式实名认证 |
| from | int | 来源 | 否 | 2=摄像开播, 5=语音开播, 7=青少年认证 |

```
douyuapp://IdentInput
```

---

### datingCall/host — 速配主持接听页

| 参数 | 类型 | 说明 | 必填 |
|------|------|------|------|
| callId | string | 通话标识 | 是 |
| firstCall | int | 是否首次通话 | 是 |
| uid | string | 发起用户 id | 是 |
| nickname | string | 发起用户昵称 | 是 |
| userIcon | string | 发起用户头像 | 是 |

```
douyuapp://datingCall/host?callId=181&firstCall=1&uid=22&nickname=abc&userIcon=icon
```

---

### datingCall/user — 速配用户通话页面

| 参数 | 类型 | 说明 | 必填 | 备注 |
|------|------|------|------|------|
| hostId | string | 主持 uid | 是 | |
| hostNickname | string | 主持昵称 | 是 | |
| hostIcon | string | 主持头像 | 是 | |
| scene | int | 发起场景 | 是 | 1=信息流页面, 2=IM私信页面 |
| firstCall | int | 是否首次通话 | 否 | 1=是, 2=否 |
| likedHost | int | 是否给主播点过赞 | 否 | 1=是, 0=否 |

```
douyuapp://datingCall/user?scene=1&firstCall=1&hostId=22&hostNickname=abc&hostIcon=icon&likedHost=1
```

---

### liveReplayList — 直播续看列表页

无参数。

```
douyuapp://liveReplayList
```

---

### coverAi — AI 封面局部调整页面

| 参数 | 类型 | 说明 | 必填 |
|------|------|------|------|
| taskid | string | AI 生成封面 id | 是 |
| rid | string | 房间 ID | 是 |
| cid1 | int | 一级分区 | 是 |
| cid2 | int | 二级分区 | 是 |
| cid3 | int | 三级分区 | 是 |

```
douyuapp://coverAi?taskid=0&rid=1&cid1=1&cid2=2&cid3=3
```

---

### publisher — 打开发布器

| 参数 | 类型 | 说明 | 必填 | 备注 |
|------|------|------|------|------|
| source | string | 来源 | 否 | 1=+号菜单, 2=鱼吧聚合页, 3=话题聚合页 |
| feedId | string | 转发的帖子 id | 否 | |
| groupId | string | 发布到鱼吧 id | 否 | |
| groupName | string | 发布到鱼吧名称 | 否 | |
| topicIds | json string[] | 话题 id 数组 | 否 | 需 urlEncode |
| topicNames | json string[] | 话题名称数组 | 否 | 需 urlEncode |

```
douyuapp://publisher?source=1
douyuapp://publisher?source=1&groupId=123&groupName=鱼吧名称&topicIds=%5B%2224438%22%2C%2224436%22%5D&topicNames=%5B%22%E5%96%94%E4%BA%86%22%2C%22%E6%91%B8%E9%B1%BC%E5%90%97%22%5D
```

---

### momentsDetail — 动态详情页

| 参数 | 类型 | 说明 | 必填 | 备注 |
|------|------|------|------|------|
| feedId | string | 动态 id | 是 | |
| groupId | string | 鱼吧 id | 否 | |
| showHalf | 0/1 | 是否半屏打开 | 否 | |
| commentId | string | 锚点评论 ID | 否 | |
| mode | int | 定位类型 | 否 | 1=定位到评论(吸顶), 2=定位到投票 |
| replyId | string | 锚点回复 ID | 否 | 非空时要求 commentId 非空 |
| reactId | string | 锚点表态 ID | 否 | |
| reactUserId | string | 锚点表态用户 ID | 否 | |
| localSource | string | 页面来源 | 是 | 上报点位用 |
| sort | string | 评论排序 | 否 | 1=热度, 2=时间，默认热度 |
| isFansTop | 0/1 | 是否被置顶 | 否 | |

```
douyuapp://momentsDetail?feedId=123&groupId=4321&showHalf=1&sort=2&isFansTop=1
```

---

### momentsMessage — 动态通知页

| 参数 | 类型 | 说明 | 必填 | 备注 |
|------|------|------|------|------|
| tab | int | Tab 类型 | 否 | 0=定位到第一个有消息的Tab, 1=评论, 2=@我, 3=赞和表态, 4=点评, 5=粉丝 |
| subTab | int | 二级子 Tab | 否 | 0=定位到第一个有消息的Tab, 1=评论, 2=点赞, 3=其他 |
| nid | int | 锚点通知 ID | 否 | |

```
douyuapp://momentsMessage?tab=1&subTab=1&nid=987
```

---

### momentsTab — 首页动态 Tab

| 参数 | 类型 | 说明 | 必填 | 备注 |
|------|------|------|------|------|
| defaultTab | string | 默认定位子 Tab | 否 | attention=关注, yuba=动态 |

```
douyuapp://momentsTab?defaultTab=attention
```

---

### fansEmblem — 粉丝徽章

| 参数 | 类型 | 说明 | 必填 | 备注 |
|------|------|------|------|------|
| webUrl | string | 加载后打开的半屏 H5 地址 | 否 | 需 encode |

```
douyuapp://fansEmblem
douyuapp://fansEmblem?webUrl=https%3A%2F%2Flive.dz11.com%2Fpages%2Ford-fans-feedback%2FuserRecord%3Frid%3D123445
```

---

### momentsMyAttention — 我的关注页面

| 参数 | 类型 | 说明 | 必填 | 备注 |
|------|------|------|------|------|
| index | int | 定位到哪个 tab | 否 | 0=直播中, 1=关播中 |

```
douyuapp://momentsMyAttention?index=0
```

---

### ~~csjBusiness — 穿山甲业务~~

| 参数 | 类型 | 说明 | 必填 | 备注 |
|------|------|------|------|------|
| type | int | 业务类型 | 是 | 1=打开短剧播放页面, 2=穿山甲H5首页 |
| code | string | 短剧播放页 code | 否 | type=1 时需要 |

```
douyuapp://csjBusiness?type=2&code=xxx
```

---

### authorReplayPage — 直播回放

| 参数 | 类型 | 说明 | 必填 | 备注 |
|------|------|------|------|------|
| authorId | string | Up 主加密 id | 是 | |
| openType | int | 打开类型 | 否 | 2=视频选集点击更多, 3=鱼吧展示(默认), 4=直播-视频-直播回看，仅 Android |
| rid | string | 房间 id | 否 | 用于打点 |
| showId | string | 传给接口拉取不同数据 | 否 | |

```
douyuapp://authorReplayPage?authorId=xxx
```

---

### userHomePage — 个人主页

| 参数 | 类型 | 说明 | 必填 | 备注 |
|------|------|------|------|------|
| id | string | uid 或 hashUid | 是 | 优先传 hashUid |
| source | string | 页面来源 | 否 | |

```
douyuapp://userHomePage?id=xxx
```

---

### momentsGroup — 鱼吧落地页

| 参数 | 类型 | 说明 | 必填 |
|------|------|------|------|
| groupId | string | 鱼吧 id | 是 |
| source | string | 来源 | 否 |

```
douyuapp://momentsGroup?groupId=123&source=1
```

---

### matchcenter — 赛事页面

| 参数 | 类型 | 说明 | 必填 | 备注 |
|------|------|------|------|------|
| manageID | string | 赛事类别 id | 否 | |
| browserTask | map | 任务 | 否 | 需 url encode |

**browserTask 参数：**

| 参数 | 类型 | 说明 | 必填 |
|------|------|------|------|
| taskType | int | 任务类型 | 是 |
| taskNum | int | 目标值 | 是 |
| bkUrl | string | 跳转来源 url | 是 |
| taskId | int | 任务 id | 是 |

```
douyuapp://matchcenter
douyuapp://matchcenter?manageID=1&browserTask=%7B%22taskType%22%3A%201%2C%22taskNum%22%3A%2010%2C%20%22taskId%22%3A%201%7D
```

---

### qqGame — QQ 小游戏

| 参数 | 类型 | 说明 | 必填 |
|------|------|------|------|
| appId | string | 斗鱼 id | 是 |
| gameId | string | 游戏 id | 是 |
| chanid | string | refer 信息 | 是 |
| adaptPlatform | string | 可玩平台 | 是 |
| ext | string | 透传参数 | 否 |

```
douyuapp://qqGame?gameId=1112137696&appId=123&chanid=3000&adaptPlatform=adr,ios&ext=ext
```

---

### anchorRecDetail — 推荐主播详情

| 参数 | 类型 | 说明 | 必填 | 备注 |
|------|------|------|------|------|
| poolId | string | 池子 ID | 否 | 预览时不用传 |
| rid | string | 房间 ID | 否 | |
| viewType | int | 查看方式 | 否 | 0=查询剩余主播, 1=查询单个主播详情(用户侧), 2=主播预览(主播侧) |

```
douyuapp://anchorRecDetail?poolId=1112137696&rid=123&viewType=1&likeType=1
```

---

### addShortcut — 创建快捷方式（仅 Android）

| 参数 | 类型 | 说明 | 必填 | 备注 |
|------|------|------|------|------|
| name | string | 快捷方式名称 | 是 | 需 urlEncode |
| targetUrl | string | 目标 H5 地址 | 是 | |
| icon | string | 图标图片地址 | 否 | 无则用兜底图标 |

```
douyuapp://addShortcut?name={游戏名}&targetUrl={目标地址}&icon={游戏图标地址}
```

---

### mailHome — 站内信首页（≥7850）

| 参数 | 类型 | 说明 | 必填 |
|------|------|------|------|
| source | int | 来源（打点用） | 是 |
| showHalf | int | 1=半屏打开 | 否 |

```
douyuapp://mailHome?showHalf=0&source=1
```

---

### mailChat — 站内信聊天页（≥7850）

| 参数 | 类型 | 说明 | 必填 | 备注 |
|------|------|------|------|------|
| uid | string | 纯数字 uid 或 hashUid | 是 | |
| source | int | 来源 | 是 | |
| showHalf | int | 1=半屏打开 | 否 | |
| showMsgList | int | 先打开会话列表页 | 否 | showHalf=1 时有效 |
| orderNumber | string | 陪玩订单号 | 否 | |
| cardID | string | 卡片 ID | 否 | |

```
douyuapp://mailChat?uid=xxx&showHalf=0&source=1
```

---

### momentsTopic — 动态话题落地页

| 参数 | 类型 | 说明 | 必填 |
|------|------|------|------|
| topicId | string | 话题 id | 是 |
| source | int | 来源 | 是 |
| feedId | string | 锚点动态 id | 否 |

```
douyuapp://momentsTopic?topicId=123&source=1
```

---

### newMatchDetail — 原生赛事详情页

| 参数 | 类型 | 说明 | 必填 | 备注 |
|------|------|------|------|------|
| leagueId | string | 联赛 ID | 是 | |
| manageId | string | 管理 ID | 是 | |
| selectPageName | string | 默认选中 tab | 否 | 传服务端返回的 tab_key |

```
douyuapp://newMatchDetail?leagueId=123&manageId=1&selectPageName=
```

---

### matchReplay — 直播间赛事回放 tab（≥7920）

| 参数 | 类型 | 说明 | 必填 |
|------|------|------|------|
| manageID | string | 赛事分类 id | 是 |
| leagueID | string | 赛事 id | 否 |

```
douyuapp://matchReplay?manageID=xxx&leagueID=yyyy
```

---

### anchorCover — 直播封面页面（≥7.9.9.9）

| 参数 | 类型 | 说明 | 必填 |
|------|------|------|------|
| enablePortCover | int | 是否有竖向封面上传权限 | 是 |
| enableLandCover | int | 是否有横向封面上传权限 | 是 |
| rid | string | 房间 ID | 否 |
| cid1 | int | 一级分区 | 否 |
| cid2 | int | 二级分区 | 是 |
| cid3 | int | 三级分区 | 否 |

```
douyuapp://anchorCover?rid=1&cid1=1&cid2=2&cid3=3&enableLandCover=1&enablePortCover=0
```

---

### diamondFans — 我的钻石粉丝页面（≥7.9.9.9）

无参数。

```
douyuapp://diamondFans
```

---

### playOrderSubmission — 陪玩下单页面（≥8.0.0.0）

| 参数 | 类型 | 说明 | 必填 |
|------|------|------|------|
| cardId | int | 技能卡片 Id | 是 |
| secondChannelId | int | 二级频道 Id | 否 |

```
douyuapp://playOrderSubmission?cardId=123&secondChannelId=567
```

---

### realNameInfo — 实名信息页面（≥8.1.0.0）

无参数。

```
douyuapp://realNameInfo
```

---

### momentsVod — 动态视频播放页

| 参数 | 类型 | 说明 | 必填 | 备注 |
|------|------|------|------|------|
| feedId | string | 动态 ID | 是 | |
| feedVidType | int | 动态视频类型 | 是 | 1=用户上传, 2=点播站视频 |
| feedVid | string | 动态视频 hashID | 是 | |
| collectionId | string | 合集 ID | 否 | 非空时需传 collectionName |
| collectionName | string | 合集名称 | 否 | |
| enterCollectionMode | int | 自动进入合集模式 | 否 | 1=是 |

```
douyuapp://momentsVod?feedId=xxx&feedVidType=2&feedVid=xxx
```

---

## 注意事项

1. 含中文或特殊字符的参数值（如 URL、昵称、名称）必须 URL encode
2. `ext` 参数的 value 也需要 encode，否则 iOS 14+ 无法解析
3. H5 schema 中，不要先调用 `exit` 桥接方法再调用 `homeTab` 等桥接，会导致 tabbar 消失
