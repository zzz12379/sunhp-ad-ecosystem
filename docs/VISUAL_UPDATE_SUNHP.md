# 图片与视频页面更新部署步骤

本次更新增加了：

- 电商商品真实图片
- 新闻站真实新闻配图
- 图文流真实帖子图片
- 短视频站 3 个本地 MP4 视频
- 广告平台真实广告素材图片

部署包：

```text
C:\Users\sunle\Documents\Codex\2026-11-25\https-platform-deepseek-com-https-platform-2\outputs\sunhp-ad-ecosystem-deploy.zip
```

> 解压后顶层目录是 `sunhp-ad-ecosystem`，必须解压到 `/www/wwwroot`。

## 1. 先停止服务

一条命令执行一次：

```bash
systemctl stop sunhp-shop
```

```bash
systemctl stop sunhp-ad
```

```bash
systemctl stop sunhp-news
```

```bash
systemctl stop sunhp-feed
```

```bash
systemctl stop sunhp-video
```

## 2. 备份现有 .env

```bash
cp /www/wwwroot/sunhp-ad-ecosystem/.env /www/wwwroot/sunhp-ad-ecosystem/.env.backup
```

## 3. 上传部署包

宝塔：

```text
文件 → /www/wwwroot → 上传 sunhp-ad-ecosystem-deploy.zip
```

上传完成后右键：

```text
解压 → 解压到 /www/wwwroot
```

选择覆盖同名文件。

确认 `.env` 仍然存在：

```bash
ls -l /www/wwwroot/sunhp-ad-ecosystem/.env
```

## 4. 修正 systemd 路径

```bash
cd /www/wwwroot/sunhp-ad-ecosystem
```

```bash
grep -H "EnvironmentFile" deploy/systemd/*.service
```

如果不是：

```text
/www/wwwroot/sunhp-ad-ecosystem/.env
```

执行：

```bash
sed -i 's#/www/wwwroot/shp-ad-ecosystem#/www/wwwroot/sunhp-ad-ecosystem#g' deploy/systemd/*.service
```

```bash
\cp -f deploy/systemd/sunhp-*.service /etc/systemd/system/
```

```bash
systemctl daemon-reload
```

## 5. 重新初始化演示数据

因为新增了图片和视频字段，需要重建演示数据：

```bash
cd /www/wwwroot/sunhp-ad-ecosystem
```

```bash
.venv/bin/python scripts/init_demo.py --reset
```

这会删除旧演示数据并重新生成：

- 6 个带真实图片的商品
- 6 条带配图的新闻
- 6 条带配图的图文流
- 3 个本地视频
- 带真实图片的广告素材

## 6. 设置权限并启动

```bash
chown -R www:www /www/wwwroot/sunhp-ad-ecosystem
```

```bash
chmod 600 /www/wwwroot/sunhp-ad-ecosystem/.env
```

分别启动：

```bash
systemctl start sunhp-ad
```

```bash
systemctl start sunhp-shop
```

```bash
systemctl start sunhp-news
```

```bash
systemctl start sunhp-feed
```

```bash
systemctl start sunhp-video
```

## 7. 验证

```bash
curl http://127.0.0.1:5101/health
curl http://127.0.0.1:5102/health
curl http://127.0.0.1:5103/health
curl http://127.0.0.1:5104/health
curl http://127.0.0.1:5105/health
```

然后浏览器打开：

```text
https://shop.sunhp.cn
https://news.sunhp.cn
https://feed.sunhp.cn
https://video.sunhp.cn
```

视频站首页顶部会直接播放本地 MP4 视频。

素材来源与授权说明见：

```text
docs/ASSETS_LICENSES.md
```
