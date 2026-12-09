# 从阿里云 ECS 到上线：sunhp.cn 五站点部署手册

本手册面向 **一台阿里云 ECS + 一个域名 sunhp.cn + 一张 SSL 证书** 的环境，从零完成系统上线。

最终部署结构：

```text
用户浏览器
   │ HTTPS 443
   ▼
宝塔 Nginx
   ├─ shop.sunhp.cn  → 127.0.0.1:5101 电商站
   ├─ ad.sunhp.cn    → 127.0.0.1:5102 广告平台
   ├─ news.sunhp.cn  → 127.0.0.1:5103 新闻站
   ├─ feed.sunhp.cn  → 127.0.0.1:5104 图文信息流
   └─ video.sunhp.cn → 127.0.0.1:5105 短视频站

MySQL 8.0 同一实例中创建 5 个独立数据库和 5 个独立账号：
sunhp_shop / sunhp_ad / sunhp_news / sunhp_feed / sunhp_video
```

> 5101–5105 是服务器内部端口，只监听 127.0.0.1，不对外开放。
> 用户只访问 80/443，Nginx 按域名反向代理到对应内部端口。

---

## 第 1 步：确认 ECS 信息

在阿里云控制台进入：

```text
云服务器 ECS → 实例
```

记录以下信息：

- 实例公网 IP，例如 `47.x.x.x`
- 操作系统，建议 Ubuntu 22.04 / Alibaba Cloud Linux 3
- 实例规格。建议至少 2 核 4 GB；2 核 2 GB 也能跑，但 MySQL 8 + 五个 Python 服务会偏紧

如果服务器是全新的、没有数据，建议使用 Ubuntu 22.04。若已有环境，不要随意重装系统。

---

## 第 2 步：配置阿里云安全组

进入：

```text
ECS → 安全组 → 配置规则 → 入方向
```

添加以下规则：

| 端口 | 协议 | 授权对象 | 用途 |
|---|---|---|---|
| 22 | TCP | 你的公网 IP/32 | SSH 管理 |
| 80 | TCP | 0.0.0.0/0 | HTTP，自动跳转 HTTPS |
| 443 | TCP | 0.0.0.0/0 | HTTPS |
| 8888 或宝塔实际端口 | TCP | 你的公网 IP/32 | 宝塔面板 |

不要放行：

- `3306`：MySQL 只允许本机访问
- `5101–5105`：Python 服务只允许 Nginx 本机访问

如果服务器内部启用了 firewalld/ufw，也要做相同放行。

---

## 第 3 步：配置 sunhp.cn 的 DNS

进入：

```text
云解析 DNS → sunhp.cn → 解析设置 → 添加记录
```

添加 5 条 A 记录：

| 主机记录 | 类型 | 记录值 | TTL |
|---|---|---|---|
| shop | A | ECS 公网 IP | 600 |
| ad | A | ECS 公网 IP | 600 |
| news | A | ECS 公网 IP | 600 |
| feed | A | ECS 公网 IP | 600 |
| video | A | ECS 公网 IP | 600 |

主域名 `@` 可以不配置，除非你还需要 `https://sunhp.cn`。

在本地验证：

```powershell
nslookup shop.sunhp.cn
nslookup ad.sunhp.cn
nslookup news.sunhp.cn
nslookup feed.sunhp.cn
nslookup video.sunhp.cn
```

五个域名都应解析到同一台 ECS 公网 IP。

---

## 第 4 步：确认 SSL 证书是否覆盖五个子域名

打开阿里云：

```text
数字证书管理服务 → SSL 证书
```

重点查看证书绑定的域名：

### 情况 A：证书是 `*.sunhp.cn`

这是泛域名证书，可以覆盖：

```text
shop.sunhp.cn
ad.sunhp.cn
news.sunhp.cn
feed.sunhp.cn
video.sunhp.cn
```

下载 Nginx 格式证书，稍后在宝塔中部署。

### 情况 B：证书只写了 `sunhp.cn`

它通常 **不能** 覆盖 `shop.sunhp.cn` 等子域名，浏览器会报证书不匹配。

此时不要强行使用，二选一：

1. 申请 `*.sunhp.cn` 泛域名证书；
2. 在宝塔中为五个子域名分别申请 Let's Encrypt 免费证书。

本项目推荐第二种，成本低，宝塔可自动续期。

---

## 第 5 步：安装宝塔面板

如果服务器已有宝塔，跳到第 6 步。

在阿里云 ECS 控制台点击“远程连接 / Workbench”，使用 root 登录，然后：

1. 打开宝塔官网 Linux 安装页面；
2. 复制当前最新安装命令；
3. 在 ECS 终端执行；
4. 保存安装完成后显示的：

```text
面板地址
用户名
密码
```

登录宝塔面板后，在“软件商店”安装：

- Nginx 1.24 或更高
- MySQL 8.0
- 可选：phpMyAdmin，仅用于查看数据库

不需要安装 PHP 网站环境，本项目后端是 Python。

安装完成后检查：

```bash
nginx -v
mysql --version
python3 --version
```

Python 需要 3.10 或更高。

Ubuntu / Debian 如果缺少 Python 虚拟环境：

```bash
apt update
apt install -y python3 python3-venv python3-pip
```

Alibaba Cloud Linux / CentOS：

```bash
dnf install -y python3 python3-pip python3-devel
```

---

## 第 6 步：上传项目到服务器

在本机将 `sunhp-ad-ecosystem` 目录压缩为 zip，注意不要包含本地 `.venv` 和 `data` 目录。

宝塔操作：

```text
文件 → /www/wwwroot → 上传 → 解压
```

最终目录必须是：

```text
/www/wwwroot/sunhp-ad-ecosystem/
├─ README.md
├─ requirements.txt
├─ adplatform/
├─ shop/
├─ media/
├─ common/
├─ scripts/
└─ deploy/
```

不要出现多套一层目录，例如：

```text
/www/wwwroot/sunhp-ad-ecosystem/sunhp-ad-ecosystem/...
```

确认目录：

```bash
cd /www/wwwroot/sunhp-ad-ecosystem
ls -la
```

创建 Python 虚拟环境：

```bash
python3 -m venv .venv
.venv/bin/pip install --upgrade pip
.venv/bin/pip install -r requirements.txt
```

检查运行用户：

```bash
id www
```

宝塔通常使用 `www` 用户；如果不存在，需要把 systemd 文件中的 `User=www` / `Group=www` 改成实际用户。

---

## 第 7 步：创建五个 MySQL 数据库

推荐使用项目自带 SQL：

```bash
cd /www/wwwroot/sunhp-ad-ecosystem
nano deploy/mysql/init.sql
```

把五个 `CHANGE_ME_*` 替换成五个不同的强密码，然后执行：

```bash
mysql -uroot -p < deploy/mysql/init.sql
```

五个数据库：

| 数据库 | 所属站点 |
|---|---|
| sunhp_shop | 电商站 |
| sunhp_ad | 广告平台 |
| sunhp_news | 新闻站 |
| sunhp_feed | 图文信息流 |
| sunhp_video | 短视频站 |

五个账号只能访问自己的数据库。验证：

```bash
mysql -h127.0.0.1 -usunhp_shop -p -e "SHOW DATABASES;"
```

结果中不应出现 `sunhp_ad` 或其他站点数据库。

如果使用宝塔“数据库”页面手动创建，请确保：

1. 每个数据库绑定一个单独用户；
2. 不把同一个账号授权给多个数据库；
3. `.env` 中的数据库主机与账号 Host 保持一致。

---

## 第 8 步：配置 .env

```bash
cd /www/wwwroot/sunhp-ad-ecosystem
cp .env.example .env
chmod 600 .env
nano .env
```

核心配置：

```dotenv
SECRET_KEY=替换成随机值
COOKIE_SECURE=true
AD_UID_COOKIE_DOMAIN=.sunhp.cn

SHOP_PUBLIC_BASE_URL=https://shop.sunhp.cn
AD_PUBLIC_BASE_URL=https://ad.sunhp.cn
NEWS_PUBLIC_BASE_URL=https://news.sunhp.cn
FEED_PUBLIC_BASE_URL=https://feed.sunhp.cn
VIDEO_PUBLIC_BASE_URL=https://video.sunhp.cn

SHOP_DATABASE_URL=mysql+pymysql://sunhp_shop:密码1@127.0.0.1:3306/sunhp_shop?charset=utf8mb4
AD_DATABASE_URL=mysql+pymysql://sunhp_ad:密码2@127.0.0.1:3306/sunhp_ad?charset=utf8mb4
NEWS_DATABASE_URL=mysql+pymysql://sunhp_news:密码3@127.0.0.1:3306/sunhp_news?charset=utf8mb4
FEED_DATABASE_URL=mysql+pymysql://sunhp_feed:密码4@127.0.0.1:3306/sunhp_feed?charset=utf8mb4
VIDEO_DATABASE_URL=mysql+pymysql://sunhp_video:密码5@127.0.0.1:3306/sunhp_video?charset=utf8mb4

SHOP_API_KEY=随机密钥1
NEWS_MEDIA_API_KEY=随机密钥2
FEED_MEDIA_API_KEY=随机密钥3
VIDEO_MEDIA_API_KEY=随机密钥4
```

生成随机值：

```bash
openssl rand -hex 32
```

执行 5 次，分别用于 SECRET_KEY、数据库密码或 API Key。

注意：

- 数据库密码如果包含 `@ # / ? :` 等字符，在 URL 中需要百分号编码；
- 不要使用 MySQL root 账号；
- `.env` 不要提交到公开 Git 仓库。

---

## 第 9 步：初始化五套数据库

```bash
cd /www/wwwroot/sunhp-ad-ecosystem
.venv/bin/python scripts/init_demo.py --reset
```

成功后，五个 MySQL 数据库会创建各自的数据表，并写入演示数据。

确认：

```bash
mysql -h127.0.0.1 -usunhp_ad -p -e "USE sunhp_ad; SHOW TABLES;"
```

应看到：

```text
members
platform_users
campaigns
creatives
user_interests
ad_requests
impressions
clicks
ledger_entries
...
```

> `--reset` 会删除已有表，仅首次部署或测试环境使用。

---

## 第 10 步：启动五个 Python 服务

复制 systemd 服务：

```bash
cd /www/wwwroot/sunhp-ad-ecosystem
cp deploy/systemd/sunhp-*.service /etc/systemd/system/
systemctl daemon-reload
systemctl enable --now sunhp-shop sunhp-ad sunhp-news sunhp-feed sunhp-video
```

设置项目权限：

```bash
chown -R www:www /www/wwwroot/sunhp-ad-ecosystem
chmod 600 /www/wwwroot/sunhp-ad-ecosystem/.env
```

项目还提供了一键运行脚本。只有在你已经完成 `.env` 和数据库初始化后，才可以执行：

```bash
cd /www/wwwroot/sunhp-ad-ecosystem
chmod +x deploy/install_runtime.sh deploy/verify_services.sh
bash deploy/install_runtime.sh
```

检查服务：

```bash
systemctl status sunhp-shop --no-pager
systemctl status sunhp-ad --no-pager
systemctl status sunhp-news --no-pager
systemctl status sunhp-feed --no-pager
systemctl status sunhp-video --no-pager
```

检查内部端口：

```bash
curl http://127.0.0.1:5101/health
curl http://127.0.0.1:5102/health
curl http://127.0.0.1:5103/health
curl http://127.0.0.1:5104/health
curl http://127.0.0.1:5105/health
```

五个接口都应返回 `status: ok`。

如果失败：

```bash
journalctl -u sunhp-shop -n 100 --no-pager
journalctl -u sunhp-ad -n 100 --no-pager
```

---

## 第 11 步：在宝塔创建五个网站

进入：

```text
网站 → 添加站点
```

分别创建：

- shop.sunhp.cn
- ad.sunhp.cn
- news.sunhp.cn
- feed.sunhp.cn
- video.sunhp.cn

站点类型选择“纯静态”即可。站点根目录不重要，因为所有请求会反向代理给 Python 服务。

然后对每个站点：

```text
设置 → 反向代理 → 添加反向代理
```

填写：

| 网站 | 目标 URL |
|---|---|
| shop.sunhp.cn | http://127.0.0.1:5101 |
| ad.sunhp.cn | http://127.0.0.1:5102 |
| news.sunhp.cn | http://127.0.0.1:5103 |
| feed.sunhp.cn | http://127.0.0.1:5104 |
| video.sunhp.cn | http://127.0.0.1:5105 |

关键设置：

- 发送域名：`$host`
- 保留 Host 请求头
- 开启 `X-Forwarded-Proto`
- 缓存：关闭
- WebSocket：不需要

如果宝塔面板的反向代理向导没有这些选项，直接使用项目文件：

```text
deploy/nginx/sunhp-ecosystem.conf
```

注意：完整 Nginx 配置与宝塔五个站点配置二选一，不要同时启用同名 `server_name`。

---

## 第 12 步：在宝塔部署 SSL

对五个站点分别进入：

```text
设置 → SSL
```

### 有 *.sunhp.cn 泛域名证书

上传/粘贴证书后，五个站点都选用同一张证书。

### 没有泛域名证书

选择：

```text
Let's Encrypt → 申请证书
```

分别给五个子域名申请，成功后开启“强制 HTTPS”。

验证证书：

```bash
curl -I https://shop.sunhp.cn
curl -I https://ad.sunhp.cn
curl -I https://news.sunhp.cn
curl -I https://feed.sunhp.cn
curl -I https://video.sunhp.cn
```

也可以运行：

```bash
bash /www/wwwroot/sunhp-ad-ecosystem/deploy/verify_services.sh
```

---

## 第 13 步：上线验收

### 13.1 健康检查

```bash
curl https://shop.sunhp.cn/health
curl https://ad.sunhp.cn/health
curl https://news.sunhp.cn/health
curl https://feed.sunhp.cn/health
curl https://video.sunhp.cn/health
```

### 13.2 精准投放链路

1. 打开 `https://shop.sunhp.cn`；
2. 进入“静界 Pro 主动降噪耳机”商品页；
3. 页面显示“本次浏览已实时上报广告平台”；
4. 打开 `https://news.sunhp.cn`；
5. 页面出现耳机广告，匹配兴趣包含“数码、耳机、降噪”；
6. 打开 `https://feed.sunhp.cn` 和 `https://video.sunhp.cn`，同样能看到匹配广告；
7. 点击广告，应经过媒体站 `/go/...` 后跳回 `https://shop.sunhp.cn/product/1`。

### 13.3 后台检查

登录：

```text
https://ad.sunhp.cn/login
```

| 角色 | 账号 | 密码 |
|---|---|---|
| 管理员 | admin | Admin123! |
| 广告投放商 | advertiser | Advertiser123! |
| 新闻媒体提供者 | news_provider | Provider123! |

检查：

- 管理员能看到会员、广告审核、兴趣档案；
- 广告主能看到曝光、点击、CTR、预算消耗；
- 媒体提供者能看到广告位和结算收益。

### 13.4 Cookie 检查

浏览器开发者工具：

```text
Application → Cookies → sunhp.cn
```

应看到：

```text
sunhp_ad_uid
Domain=.sunhp.cn
Secure
HttpOnly
SameSite=Lax
```

### 13.5 数据库隔离检查

```bash
mysql -h127.0.0.1 -usunhp_shop -p -e "SHOW DATABASES;"
```

只能看到：

```text
information_schema
sunhp_shop
```

不能看到其他四个数据库。

---

## 第 14 步：上线后的必要加固

1. 修改所有演示账号密码；
2. 更换全部 API Key；
3. 确保 `.env` 权限为 600；
4. 删除或限制 `scripts/init_demo.py` 的执行权限；
5. MySQL 3306 不对公网开放；
6. 宝塔开启 HTTPS、登录告警、二次验证；
7. 对五个 MySQL 数据库设置每日备份；
8. 给 ECS 和云盘创建自动快照；
9. 不要直接使用阿里云主账号日常运维，建议创建 RAM 子用户。

---

## 第 15 步：重载与排错

修改 Python 代码后：

```bash
systemctl restart sunhp-shop sunhp-ad sunhp-news sunhp-feed sunhp-video
```

修改 Nginx 后：

```bash
nginx -t
nginx -s reload
```

### 502 Bad Gateway

```bash
systemctl status sunhp-shop --no-pager
journalctl -u sunhp-shop -n 100 --no-pager
curl http://127.0.0.1:5101/health
```

常见原因：

- 项目路径写错；
- `.venv` 不存在；
- 依赖未安装；
- 数据库连接失败；
- systemd 运行用户无权限。

### 媒体站没有广告

依次检查：

1. 同一浏览器是否先访问过电商商品页；
2. 广告计划是否 ACTIVE；
3. 素材是否 APPROVED；
4. 预算是否耗尽；
5. 行为上报是否成功；
6. API Key 是否与初始化数据一致。

### Cookie 不共享

确认：

```dotenv
COOKIE_SECURE=true
AD_UID_COOKIE_DOMAIN=.sunhp.cn
```

然后：

```bash
systemctl restart sunhp-shop sunhp-ad sunhp-news sunhp-feed sunhp-video
```

---

## 最短执行顺序

如果只想看主干流程：

1. 安全组放行 22/80/443/宝塔端口；
2. DNS 添加 5 条 A 记录；
3. 安装宝塔、Nginx、MySQL 8；
4. 上传项目到 `/www/wwwroot/sunhp-ad-ecosystem`；
5. 创建 5 个独立数据库和账号；
6. 配置 `.env`；
7. 安装 Python 依赖；
8. 运行 `scripts/init_demo.py --reset`；
9. 启动 5 个 systemd 服务；
10. 宝塔创建 5 个站点并反向代理到 5101–5105；
11. 给 5 个站点配置 SSL；
12. 按验收流程测试精准广告闭环。
