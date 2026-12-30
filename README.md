# SunHP 多站点广告精准投放生态圈

期末项目：**多站点广告精准投放生态圈的设计与实现**

本项目已实现 5 个可独立部署的站点：

| 站点 | 生产域名 | 本地端口 | 独立数据库 | 主要职责 |
|---|---|---:|---|---|
| 电商站 | `shop.sunhp.cn` | 5101 | `sunhp_shop` / `shop.db` | 商品管理、浏览行为实时上报 |
| 广告平台 | `ad.sunhp.cn` | 5102 | `sunhp_ad` / `adplatform.db` | 会员、审核、画像、匹配、曝光点击结算 |
| 新闻媒体 | `news.sunhp.cn` | 5103 | `sunhp_news` / `news.db` | 新闻内容、请求并展示匹配广告 |
| 图文信息流 | `feed.sunhp.cn` | 5104 | `sunhp_feed` / `feed.db` | 仿微博信息流、信息流广告 |
| 短视频站 | `video.sunhp.cn` | 5105 | `sunhp_video` / `video.db` | 仿短视频流、视频页广告 |

> 关键隔离原则：五个站点不连接同一个业务库，不跨库 JOIN，不直接读取对方表。所有跨站协作只经过 HTTPS API。本地演示使用 5 个独立 SQLite 文件；生产环境使用 5 个独立 MySQL 库和 5 个只能访问自身库的 MySQL 账号。

## 1. 已实现的核心闭环

1. 用户打开 `shop.sunhp.cn`，系统分配 `.sunhp.cn` 域下匿名标识 `sunhp_ad_uid`。
2. 用户查看商品、加购时，电商站通过 `POST /api/v1/behaviors` 实时上报广告平台。
3. 广告平台将商品分类和标签写入匿名兴趣档案，并按 7 天半衰期衰减旧兴趣。
4. 用户打开任一媒体站，媒体后端携带自己的 API Key、匿名用户标识、广告位代码请求广告平台。
5. 广告平台只选择“审核通过 + 预算可用 + 兴趣标签命中”的广告，返回素材和唯一请求令牌。
6. 媒体站上报曝光；用户点击后，媒体站上报点击并跳转电商落地页。
7. 平台分别按 CPM 或 CPC 计价，写入预算消耗、媒体收益台账，事件具备幂等性。

## 2. 扩展功能

- 支持商品、新闻、图文流和短视频封面图片
- 支持本地 MP4 视频播放
- 五个站点页头动态显示北京时间、星期和当前时间
- 广告主新建广告时支持上传 JPG、PNG、WEBP 图片
- 管理员审核广告时可以查看素材图片
- 电商商家后台支持从商品一键创建广告
- 自动预填商品标题、描述、兴趣标签、落地页和商品图片
- 管理员日志中心支持筛选、搜索和 CSV 导出

## 3. 本地运行

### Windows PowerShell

```powershell
cd outputs\sunhp-ad-ecosystem
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe scripts\init_demo.py --reset
.\.venv\Scripts\python.exe scripts\run_dev.py
```

### Linux / macOS

```bash
cd outputs/sunhp-ad-ecosystem
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python scripts/init_demo.py --reset
.venv/bin/python scripts/run_dev.py
```

打开 `http://127.0.0.1:5101`。

演示路径：

**打开“静界 Pro 主动降噪耳机”商品页 → 点击新闻站/图文流/视频站 → 观察广告与“匹配兴趣”标签 → 点击广告回到商品落地页。**

三个媒体站使用同一个浏览器匿名标识，因此都会根据刚才浏览的耳机兴趣匹配广告。

## 4. 演示账号

| 系统 | 用户名 | 密码 | 角色 |
|---|---|---|---|
| 广告平台 | `admin` | `Admin123!` | 系统管理员 |
| 广告平台 | `advertiser` | `Advertiser123!` | 广告投放商（属于电商会员） |
| 广告平台 | `news_provider` | `Provider123!` | 新闻站广告位提供者 |
| 广告平台 | `feed_provider` | `Provider123!` | 图文流广告位提供者 |
| 广告平台 | `video_provider` | `Provider123!` | 视频站广告位提供者 |
| 电商站 | `merchant` | `Merchant123!` | 电商商家 |

本地广告平台入口：`http://127.0.0.1:5102/login`。  
线上广告平台入口：`https://ad.sunhp.cn/login`。

## 5. 日志与审计

系统记录业务日志、操作审计和 HTTP 访问日志。

### 5.1 业务日志

| 日志类型 | 数据库表 | 主要内容 |
|---|---|---|
| 电商行为日志 | `behavior_logs` | 浏览、加购、上报成功/失败、错误信息 |
| 广告行为事件 | `behavior_events` | 商品、分类、兴趣标签、行为权重、时间 |
| 广告请求 | `ad_requests` | 匿名用户、媒体、广告位、匹配广告、匹配分数 |
| 曝光记录 | `impressions` | 广告请求、媒体、曝光费用、上报时间 |
| 点击记录 | `clicks` | 广告请求、媒体、点击费用、上报时间 |
| 结算台账 | `ledger_entries` | 广告计划、媒体、CPM/CPC 事件、金额 |
| 管理员操作 | `admin_audits` | 创建会员、启停会员、审核广告、修改兴趣档案 |

### 5.2 管理员日志中心

管理员登录后访问：

```text
https://ad.sunhp.cn/admin/logs
```

日志中心支持：

- 查看管理员审计
- 查看电商行为事件
- 查看广告请求
- 查看曝光和点击
- 查看结算记录
- 按来源筛选
- 按关键词搜索
- 查看 JSON 详情
- 导出 CSV

日志中心显示时间统一转换为北京时间 `Asia/Shanghai`。

### 5.3 服务器访问日志

广告平台的 HTTP 请求会写入 systemd journal：

```bash
journalctl -u sunhp-ad -n 100 --no-pager
```

可看到类似：

```text
http_access method=GET path=/admin/logs status=200 ip=... actor=admin
```

其他站点日志：

```bash
journalctl -u sunhp-shop -n 100 --no-pager
journalctl -u sunhp-news -n 100 --no-pager
journalctl -u sunhp-feed -n 100 --no-pager
journalctl -u sunhp-video -n 100 --no-pager
```

Nginx 日志位于：

```text
/www/wwwlogs/
```

## 6. 验证

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

启动 `run_dev.py` 后，在另一个终端执行：

```powershell
.\.venv\Scripts\python.exe scripts\smoke_test.py
```

端到端脚本会验证：

- 电商浏览事件实时到达广告平台；
- 新闻、图文流、视频三个媒体站返回与耳机兴趣匹配的广告；
- 广告点击上报并跳转电商落地页；
- 曝光、点击和费用台账均生成。

## 7. 主要目录

```text
sunhp-ad-ecosystem/
├─ adplatform/              # 广告平台：后台、API、广告审核和日志中心
│  ├─ app.py
│  ├─ models.py
│  ├─ services.py
│  └─ log_center.py         # 管理员日志中心与 HTTP 请求日志
├─ shop/                    # 电商站：商品、商家后台、行为上报
├─ media/                   # 三个独立媒体服务，共享代码但不共享数据库
│  ├─ news_app.py           # 新闻站
│  ├─ feed_app.py           # 图文信息流
│  └─ video_app.py          # 短视频站
├─ common/                  # 数据库工厂、HTTP 客户端、密码/API Key、Cookie 工具
├─ scripts/                 # 初始化、本地启动、端到端测试
├─ tests/                   # 定向、结算、数据库隔离测试
├─ deploy/                  # Nginx、systemd、MySQL 初始化
└─ docs/                    # 架构、部署、需求映射、答辩提纲
```

## 8. 生产部署

如果是第一次从阿里云 ECS、域名和 SSL 开始部署，请按 `docs/FROM_ZERO_SHP.md` 操作。该手册覆盖：

- 阿里云安全组与 DNS
- SSL 证书与子域名
- 宝塔面板、Nginx、MySQL
- 五个独立数据库和账号
- Python 虚拟环境与 systemd
- 五个站点反向代理
- 精准广告闭环验收与故障排查

生产域名规划：

| 站点 | 域名 | 内部端口 |
|---|---|---:|
| 电商站 | `shop.sunhp.cn` | 5101 |
| 广告平台 | `ad.sunhp.cn` | 5102 |
| 新闻站 | `news.sunhp.cn` | 5103 |
| 图文流 | `feed.sunhp.cn` | 5104 |
| 视频站 | `video.sunhp.cn` | 5105 |

相关配置：

- MySQL 初始化脚本：`deploy/mysql/init.sql`
- systemd 服务：`deploy/systemd/`
- Nginx 配置：`deploy/nginx/sunhp-ecosystem.conf`

## 9. 需要注意

- 广告主图片上传功能已实现，图片保存在 `adplatform/static/creative/`
- 对象存储和 CDN 素材托管尚未实现
- 支付、实名认证、发票和复杂反作弊尚未实现
- 生产环境必须替换 `.env` 中全部演示密钥
- `init_demo.py --reset` 会清空数据库，只能用于首次初始化或测试环境
- 匿名标识只用于兴趣匹配，不包含姓名、手机号等个人信息
