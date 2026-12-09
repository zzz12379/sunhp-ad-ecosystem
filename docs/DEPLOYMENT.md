# 宝塔面板生产部署指南

本文针对阿里云 ECS + 宝塔 Linux 环境编写：

- 域名：`sunhp.cn`
- 服务器：阿里云 ECS 公网 IP（在控制台查看）
- 面板：宝塔
- Web 服务器：Nginx
- 数据库：MySQL 8.0
- 已存在 SSL 证书
- DNS：将 `shop`、`ad`、`news`、`feed`、`video` 解析到 ECS 公网 IP

## 1. 域名与端口规划

| 子域名 | 服务 | 本机监听 | systemd 服务 |
|---|---|---:|---|
| `shop.sunhp.cn` | 电商站 | `127.0.0.1:5101` | `sunhp-shop.service` |
| `ad.sunhp.cn` | 广告平台 | `127.0.0.1:5102` | `sunhp-ad.service` |
| `news.sunhp.cn` | 新闻站 | `127.0.0.1:5103` | `sunhp-news.service` |
| `feed.sunhp.cn` | 图文信息流 | `127.0.0.1:5104` | `sunhp-feed.service` |
| `video.sunhp.cn` | 短视频站 | `127.0.0.1:5105` | `sunhp-video.service` |

五个 Python 服务只监听 `127.0.0.1`，不直接暴露端口。对外统一由 Nginx 443 端口进入。

## 2. 上传项目

建议目录：

```bash
mkdir -p /www/wwwroot
cd /www/wwwroot
# 将 sunhp-ad-ecosystem 目录上传到 /www/wwwroot/sunhp-ad-ecosystem
cd /www/wwwroot/sunhp-ad-ecosystem
```

服务器需要 Python 3.10+。先安装虚拟环境与依赖：

```bash
python3 -m venv .venv
.venv/bin/pip install --upgrade pip
.venv/bin/pip install -r requirements.txt
```

## 3. 创建五个独立 MySQL 数据库

打开宝塔“数据库”页面，或使用 MySQL 命令行执行：

```bash
mysql -uroot -p < deploy/mysql/init.sql
```

执行前必须编辑 [`deploy/mysql/init.sql`](../deploy/mysql/init.sql)，把五个 `CHANGE_ME_...` 替换成不同的强密码。

创建结果：

```text
sunhp_shop    ← 只能被 sunhp_shop 账号访问
sunhp_ad      ← 只能被 sunhp_ad 账号访问
sunhp_news    ← 只能被 sunhp_news 账号访问
sunhp_feed    ← 只能被 sunhp_feed 账号访问
sunhp_video   ← 只能被 sunhp_video 账号访问
```

可以用以下命令验证账号隔离：

```bash
mysql -usunhp_shop -p -e "SHOW DATABASES;"
```

结果中只应看到 `information_schema` 与 `sunhp_shop`，不能看到 `sunhp_ad` 或其他站点数据库。

## 4. 配置 `.env`

```bash
cp .env.example .env
chmod 600 .env
```

将 `.env` 中的全部 `CHANGE_ME`、`replace-*` 和示例密钥替换为随机值。生成随机值的示例：

```bash
openssl rand -hex 32
```

需要重点确认：

```dotenv
COOKIE_SECURE=true
AD_UID_COOKIE_DOMAIN=.sunhp.cn

SHOP_PUBLIC_BASE_URL=https://shop.sunhp.cn
AD_PUBLIC_BASE_URL=https://ad.sunhp.cn
NEWS_PUBLIC_BASE_URL=https://news.sunhp.cn
FEED_PUBLIC_BASE_URL=https://feed.sunhp.cn
VIDEO_PUBLIC_BASE_URL=https://video.sunhp.cn

SHOP_DATABASE_URL=mysql+pymysql://sunhp_shop:密码@127.0.0.1:3306/sunhp_shop?charset=utf8mb4
AD_DATABASE_URL=mysql+pymysql://sunhp_ad:密码@127.0.0.1:3306/sunhp_ad?charset=utf8mb4
NEWS_DATABASE_URL=mysql+pymysql://sunhp_news:密码@127.0.0.1:3306/sunhp_news?charset=utf8mb4
FEED_DATABASE_URL=mysql+pymysql://sunhp_feed:密码@127.0.0.1:3306/sunhp_feed?charset=utf8mb4
VIDEO_DATABASE_URL=mysql+pymysql://sunhp_video:密码@127.0.0.1:3306/sunhp_video?charset=utf8mb4

SHOP_API_KEY=替换成第一个随机密钥
NEWS_MEDIA_API_KEY=替换成第二个随机密钥
FEED_MEDIA_API_KEY=替换成第三个随机密钥
VIDEO_MEDIA_API_KEY=替换成第四个随机密钥
```

注意：平台会员表中的 API Key 哈希由初始化脚本根据这些环境变量生成。若以后更换 API Key，需要同步更新平台会员表，不能只改 `.env`。

## 5. 首次初始化数据库

**只允许在首次部署或测试环境执行。**

```bash
cd /www/wwwroot/sunhp-ad-ecosystem
.venv/bin/python scripts/init_demo.py --reset
```

该命令会：

1. 在五个 MySQL 库中创建各自的数据表。
2. 写入演示会员、账号、广告位、广告、商品和媒体内容。
3. 为媒体会员写入与 `.env` 对应的 API Key 哈希。

如需正式从空数据开始，可保留管理员和会员账号，删除演示商品/广告；或在初始化后从后台停用演示广告。不要在生产数据存在后再次运行 `--reset`。

## 6. 用 systemd 托管五个服务

复制服务文件：

```bash
cp deploy/systemd/sunhp-*.service /etc/systemd/system/
systemctl daemon-reload
systemctl enable --now sunhp-ad sunhp-shop sunhp-news sunhp-feed sunhp-video
```

检查状态：

```bash
systemctl status sunhp-ad
systemctl status sunhp-shop
systemctl status sunhp-news
systemctl status sunhp-feed
systemctl status sunhp-video
```

检查健康接口：

```bash
curl http://127.0.0.1:5101/health
curl http://127.0.0.1:5102/health
curl http://127.0.0.1:5103/health
curl http://127.0.0.1:5104/health
curl http://127.0.0.1:5105/health
```

如果部署目录不是 `/www/wwwroot/sunhp-ad-ecosystem`，需要同步修改五个 `.service` 文件中的 `WorkingDirectory`、`EnvironmentFile` 和 `ExecStart` 路径。

## 7. Nginx 配置

### 方式 A：直接使用完整配置

编辑 [`deploy/nginx/sunhp-ecosystem.conf`](../deploy/nginx/sunhp-ecosystem.conf)：

1. 确认证书路径。
2. 复制到宝塔 Nginx 配置目录。
3. 如果宝塔已经创建了同名站点配置，先删除重复配置，避免 `server_name` 冲突。
4. 执行：

```bash
nginx -t
nginx -s reload
```

宝塔常见证书路径：

```text
/www/server/panel/vhost/cert/sunhp.cn/fullchain.pem
/www/server/panel/vhost/cert/sunhp.cn/privkey.pem
```

### 方式 B：在宝塔逐个创建站点（更直观）

在“网站”中创建五个站点：

- `shop.sunhp.cn`
- `ad.sunhp.cn`
- `news.sunhp.cn`
- `feed.sunhp.cn`
- `video.sunhp.cn`

为每个站点设置“反向代理”：

| 站点 | 代理目标 |
|---|---|
| `shop.sunhp.cn` | `http://127.0.0.1:5101` |
| `ad.sunhp.cn` | `http://127.0.0.1:5102` |
| `news.sunhp.cn` | `http://127.0.0.1:5103` |
| `feed.sunhp.cn` | `http://127.0.0.1:5104` |
| `video.sunhp.cn` | `http://127.0.0.1:5105` |

然后在宝塔“SSL”中为每个站点部署证书。若已有 `*.sunhp.cn` 泛域名证书，可五个站点复用同一证书。

### SSL 检查

- 确认 `https://shop.sunhp.cn` 等五个域名全部能打开。
- `sunhp_ad_uid` Cookie 在生产环境应为 `Secure`、`HttpOnly`、`SameSite=Lax`、Domain=`.sunhp.cn`。
- 浏览器开发者工具 Application → Cookies 中检查。
- 不要给广告平台后台设置跨域 Cookie Domain，后台登录 Session 仅属于 `ad.sunhp.cn`。

## 8. 上线后验收

1. 打开 `https://shop.sunhp.cn/product/1`。
2. 打开浏览器开发者工具，确认 `sunhp_ad_uid` 在 `.sunhp.cn` 下。
3. 打开 `https://news.sunhp.cn`，应出现“静界 Pro”耳机广告。
4. 查看广告下方“匹配兴趣”，应包含数码/耳机/降噪。
5. 点击广告，应经过 `news.sunhp.cn/go/...`，上报点击后跳转 `shop.sunhp.cn/product/1`。
6. 登录 `https://ad.sunhp.cn/login`：
   - `advertiser / Advertiser123!` 查看曝光、点击、CTR、消耗；
   - `news_provider / Provider123!` 查看媒体收益；
   - `admin / Admin123!` 查看会员、审核、兴趣档案。
7. 管理员后台“广告审核”中处理“森眠记忆枕睡眠计划”的待审核广告。
8. 广告主后台新建一条计划，确认进入待审核状态。

## 9. 安全加固清单

- 修改全部演示密码。
- 替换所有 API Key 和 `SECRET_KEY`。
- `.env` 权限设为 `600`，所有者为运行服务的 `www` 用户。
- 只开放 22、80、443；5101–5105 不加入安全组/防火墙放行。
- 宝塔面板开启 HTTPS、二次验证和登录告警。
- MySQL 不对公网开放 3306。
- 定期备份五个数据库和项目 `.env`，分别恢复验证。
- 配置日志轮转或使用 journald 容量限制。
- 生产环境建议加 Redis 做频控，加入对象存储/CDN 托管素材。

## 10. 常见问题

### `502 Bad Gateway`

```bash
systemctl status sunhp-ad
journalctl -u sunhp-ad -n 100 --no-pager
curl http://127.0.0.1:5102/health
```

常见原因：虚拟环境路径错误、依赖未安装、MySQL 密码错误、端口被占用。

### 媒体站显示“暂无匹配广告”

1. 先在电商站打开耳机商品页。
2. 确认商品页显示“本次浏览已实时上报广告平台”。
3. 用同一浏览器访问媒体站。
4. 检查 `shop` 会员和媒体 API Key 是否匹配。
5. 检查广告计划是否为 ACTIVE、素材是否 APPROVED、预算是否可用。

### Cookie 没有跨子域共享

检查 `.env`：

```dotenv
COOKIE_SECURE=true
AD_UID_COOKIE_DOMAIN=.sunhp.cn
```

然后重启五个服务。

### 点击广告后仍停在媒体站

检查 Nginx 是否保留了 `/go/` 路径；本项目没有改写 URL 前缀，直接 `proxy_pass` 即可。
