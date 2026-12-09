# 需求—实现对照表

| 题目要求 | 实现位置 | 验收方式 |
|---|---|---|
| 至少三个相互独立的网站 | `shop/`、`adplatform/`、`media/news_app.py`、`media/feed_app.py`、`media/video_app.py`，共 5 站 | 分别访问 5101–5105 五个端口或五个子域名 |
| 网站后台数据库不允许直接共享 | 五个独立数据库 URL；媒体/电商代码不导入广告平台模型；MySQL 五账号隔离 | `tests/test_isolation.py`、`deploy/mysql/init.sql` |
| 电商网站独立建站、独立数据库 | `shop/` + `sunhp_shop` | 商家后台增删改商品 |
| 电商是广告平台会员 | 广告平台 `members` 中 `shop` 为 `ECOMMERCE` 类型 | 管理员“会员与账号”页面 |
| 电商管理商品 | `shop.app` 商家后台 `/merchant` | 使用 `merchant / Merchant123!` 登录 |
| 创建广告素材、预算并提交审核 | 广告平台 `/campaign/new`，支持标题、描述、预算、出价、标签和图片上传 | 使用 `advertiser / Advertiser123!` 新建广告，状态进入 PENDING；管理员审核时可查看素材图片 |
| 电商商品一键创建广告 | 商家后台商品行/编辑页的“创建广告” | 跳转广告平台并自动预填商品标题、描述、标签、落地页和图片 |
| 浏览行为实时上报广告平台 | 商品详情 `submit_behavior()`，广告平台 `/api/v1/behaviors` | 商品页显示“已实时上报”；`behavior_logs.status=SENT` |
| 广告平台三类角色 | `PlatformUser.role`：ADMIN / ADVERTISER / INVENTORY | 分别使用 admin、advertiser、news_provider 登录 |
| 管理员管理会员 | `/admin/members`，支持新增、启停会员和账号 | 管理员后台操作 |
| 管理员审核广告 | `/admin/reviews`，通过/驳回并记录备注 | 处理待审核“森眠记忆枕”计划 |
| 维护用户兴趣档案 | `/admin/profiles`，查看标签与分数、手工写入校正 | 管理员后台操作 |
| 广告位提供者账号属于媒体 | `news_provider`、`feed_provider`、`video_provider` 绑定媒体会员 | 登录后只看到自身广告位与收益 |
| 媒体网站带用户标识请求广告 | 浏览器 `.sunhp.cn` 匿名 Cookie，媒体后端传给 `/api/v1/ad/request` | 浏览器 Cookie 与广告请求日志 |
| 电商浏览内容影响媒体广告 | `user_interests` 标签匹配、`select_ad()` | 浏览耳机商品后，三个媒体站均显示耳机广告 |
| 至少 3 个媒体形态 | 新闻、仿微博图文流、仿抖音竖屏短视频 | `news`、`feed`、`video` 三站 |
| 媒体上报曝光、点击 | `/api/v1/ad/impression`、`/api/v1/ad/click`，由媒体后端调用 | 媒体提供者后台看到有效曝光/点击 |
| 按曝光、点击结算费用 | CPM 曝光计费、CPC 点击计费；`impressions`、`clicks`、`ledger_entries` | 广告主后台显示消耗；媒体后台显示收益 |
| 投放商查询投放数据 | `/advertiser`、`/campaign/<id>` | 曝光、点击、CTR、消耗、最近匹配请求 |
| 至少 3 个网站独立部署 | 5 个 gunicorn 服务、5 个 Nginx server block | `deploy/systemd`、`deploy/nginx` |
| 已有服务器、域名、SSL、Nginx、MySQL | 采用子域名 + 反向代理 + MySQL 独立库方案 | 按 `docs/DEPLOYMENT.md` 上线 |

## 额外完成项

- 广告点击令牌幂等，重复曝光/点击不重复扣费。
- 兴趣分数 7 天半衰期衰减。
- 管理员操作审计。
- 行为上报失败留痕。
- 成本、收益统一台账。
- 媒体 API Key 只存哈希。
- 后台 CSRF 防护与角色路由隔离。
