# 系统架构设计

## 1. 设计目标

项目需要模拟电商、广告平台、媒体三类相互独立的网站，并实现“用户在电商看过的内容，会反映到媒体站广告”的精准投放闭环。因此架构的第一原则不是代码分目录，而是：

1. **数据库物理隔离**：每个站点独立数据库、独立数据库账号。
2. **业务边界独立**：广告平台不直接访问电商表或媒体表。
3. **跨站协议化协作**：只允许 HTTPS API，请求可鉴权、可追踪、可幂等。
4. **用户标识最小化**：只传递匿名标识，不传递个人身份信息。
5. **结算闭环**：媒体上报曝光/点击，平台按 CPM/CPC 记录预算和媒体收益。

## 2. 总体拓扑

```text
                       浏览器（同一父域 Cookie: .sunhp.cn）
                                      │
       ┌──────────────┬───────────────┼────────────────┬──────────────┐
       │              │               │                │              │
 shop.sunhp.cn   news.sunhp.cn    feed.sunhp.cn   video.sunhp.cn   ad.sunhp.cn
       │              │               │                │              │
 shop:5101       news:5103        feed:5104        video:5105      ad:5102
       │              └───────────────┴────────────────┘              │
       │                         HTTPS API 请求广告/上报曝光点击          │
       └──────────────────────── 行为上报 ─────────────────────────────┘

独立数据库：
sunhp_shop | sunhp_news | sunhp_feed | sunhp_video | sunhp_ad
```

五个站点可由同一台服务器承载，也可以是五台服务器。它们只共享域名信任边界和 API 协议，不共享业务数据库。

## 3. 站点职责

### 3.1 电商站 `shop.sunhp.cn`

- 商品目录与商品详情。
- 商家后台：新增、编辑、上下架商品。
- 商品浏览、加入购物车事件。
- 生成 `.sunhp.cn` 匿名用户标识 `sunhp_ad_uid`。
- 使用 `SHOP_API_KEY` 调用广告平台行为接口。
- 在电商库内保存上报日志/发件箱，网络失败时保留失败状态，不阻塞购物页面。

电商数据库表：

| 表 | 作用 |
|---|---|
| `merchants` | 商家 |
| `merchant_users` | 商家后台账号 |
| `products` | 商品、分类、兴趣标签 |
| `behavior_logs` | 已上报/失败的行为事件日志 |

### 3.2 广告平台 `ad.sunhp.cn`

广告平台是唯一掌握“会员关系、广告计划、审核结果、兴趣档案、广告请求、曝光点击、结算台账”的系统。

数据库表：

| 表 | 作用 |
|---|---|
| `members` | 电商会员、媒体会员，保存会员状态和 API Key 哈希 |
| `platform_users` | 系统管理员、广告投放商、广告位提供者 |
| `ad_slots` | 媒体会员的广告位 |
| `campaigns` | 预算、出价、投放期、落地页、计划状态 |
| `creatives` | 素材标题、描述、主题色、目标标签、审核状态 |
| `behavior_events` | 电商上报的原始行为事件 |
| `user_interests` | 匿名用户兴趣标签及分数 |
| `ad_requests` | 每次匹配产生的广告请求和唯一令牌 |
| `impressions` | 媒体上报的曝光及费用 |
| `clicks` | 媒体上报的点击及费用 |
| `ledger_entries` | 广告主消耗与媒体收益的统一台账 |
| `admin_audits` | 管理员操作审计 |

### 3.3 三个媒体站

- `news.sunhp.cn`：新闻首页横幅 `NEWS_HOME_TOP`。
- `feed.sunhp.cn`：信息流第三条 `FEED_INLINE_01`。
- `video.sunhp.cn`：视频页右侧 `VIDEO_SIDEBAR_01`。

每个媒体站拥有独立的 `content_items` 表，只保存自己的文章、帖子或视频信息。媒体站不知道商品详情，也不查询广告平台数据库，只进行以下 API 调用：

1. `POST /api/v1/ad/request`：携带匿名用户标识和广告位代码。
2. `POST /api/v1/ad/impression`：广告渲染后上报曝光。
3. `POST /api/v1/ad/click`：用户点击时上报点击并获取落地页。

## 4. 精准投放流程

```mermaid
sequenceDiagram
    participant U as 用户浏览器
    participant S as 电商站
    participant A as 广告平台
    participant M as 媒体站
    U->>S: 打开商品详情
    S->>A: POST /api/v1/behaviors (API Key + uid + 商品标签)
    A->>A: 更新 user_interests（衰减 + 加权）
    S-->>U: 返回商品页，设置 .sunhp.cn 匿名 uid
    U->>M: 打开新闻/图文流/视频站
    M->>A: POST /api/v1/ad/request (API Key + uid + slot)
    A->>A: 查询兴趣、可用预算、审核通过素材
    A-->>M: 返回命中标签的素材 + request_token
    M->>A: POST /api/v1/ad/impression
    A->>A: 记录曝光、CPM 计费、预算消耗
    M-->>U: 渲染广告
    U->>M: 点击广告
    M->>A: POST /api/v1/ad/click
    A-->>M: 返回落地页，记录 CPC 计费（如为 CPC）
    M-->>U: 302 跳转 shop.sunhp.cn
```

## 5. 兴趣画像算法

### 5.1 事件权重

| 行为 | 基础权重 |
|---|---:|
| 浏览 `view` | 1.0 |
| 加购 `add_to_cart` | 3.0 |
| 购买 `purchase` | 5.0 |

每次更新前，历史兴趣按 7 天半衰期进行指数衰减：

```text
new_score = old_score × 0.5 ^ (距今小时数 / (7 × 24))
```

随后对本次商品分类与标签加权；单用户最多保留 24 个主要标签。

### 5.2 广告匹配

对每个在投广告：

1. 计划状态必须为 `ACTIVE`。
2. 素材审核状态必须为 `APPROVED`。
3. 当前时间在 `start_at` 与 `end_at` 之间。
4. `budget_spent < budget_total`。
5. 定向标签和用户画像至少命中一个。
6. 排序分数：`兴趣匹配总分 × 100 + 出价`。
7. 选择最高分广告并生成唯一 `request_token`。

没有命中时返回“暂无匹配广告”，不展示无关广告。

### 5.3 频控与反作弊扩展

当前教学 MVP 已实现曝光、点击、结算的请求级幂等，即同一 `request_token` 的重复曝光和重复点击不会重复扣费。生产环境可继续增加：

- 同一用户/广告位 5 分钟频控；
- IP 代理识别；
- 点击时间与曝光时间最小间隔；
- 媒体质量评分；
- 无效流量退款与结算复核。

## 6. 结算模型

### CPM

```text
单次曝光费用 = CPM 出价 / 1000
```

### CPC

```text
单次点击费用 = CPC 出价
```

- 每次曝光/点击都会写入 `ledger_entries`。
- `campaigns.budget_spent` 同步累计。
- 媒体后台按 `media_member_id` 汇总预估收益。
- 请求令牌与事件类型组合唯一，重复上报只返回之前的结果。

## 7. 身份与安全

### 7.1 匿名用户标识

- Cookie 名：`sunhp_ad_uid`
- 生产域：`.sunhp.cn`
- 属性：`HttpOnly; Secure; SameSite=Lax`
- 值：随机 URL-safe token
- 用途：只用于关联同一浏览器在电商和媒体站上的匿名兴趣

该 Cookie 不是数据库共享，也不包含账号、姓名或手机号。

### 7.2 API 鉴权

- 电商会员使用 `SHOP_API_KEY` 调用行为上报 API。
- 每个媒体会员使用各自的 `*_MEDIA_API_KEY` 请求广告、上报曝光和点击。
- 广告平台只保存 SHA-256 哈希，不保存明文 Key。
- 广告请求令牌只属于创建它的媒体会员；其他媒体会员无法上报该令牌。

### 7.3 后台安全

- 密码使用 Werkzeug 哈希。
- 后台表单使用 CSRF Token。
- 角色隔离：管理员、广告投放商、广告位提供者只能访问各自页面。
- 广告投放商只能查看/操作自己所属电商会员的广告计划。
- 媒体提供者只能查看自己会员的广告位与收益。

## 8. 独立数据库约束如何落实

1. 五个默认数据库 URL 分别是 `shop.db`、`adplatform.db`、`news.db`、`feed.db`、`video.db`。
2. 生产环境五个 URL 指向五个不同 MySQL schema。
3. `deploy/mysql/init.sql` 为每个 schema 创建独立 MySQL 用户。
4. 每个账号只拥有自己 schema 的权限，无法跨库查询。
5. 业务代码中电商和媒体站都没有导入 `adplatform.models`，只调用 HTTP API。
6. `tests/test_isolation.py` 对边界进行静态检查。

## 9. 系统扩展方向

- Redis 频控与热点画像缓存。
- 广告素材上传到对象存储/CDN。
- 多广告位竞价与预算平滑。
- 事件总线/Kafka 替代同步行为上报。
- 媒体回传 OpenRTB 协议。
- 结算账单、对账和发票。
- 多租户商家与 RBAC 细粒度权限。
