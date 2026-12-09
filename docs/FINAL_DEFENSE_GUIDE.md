# SunHP 多站点广告精准投放生态圈 · 最终答辩演示手册

日期：2026-12-02

## 一、项目一句话介绍

本项目由 **5 个独立网站、5 个独立数据库**组成，模拟“电商商家投放广告、广告平台审核分发、媒体网站展示广告”的完整生态，实现：

```text
电商浏览商品
→ 实时上报行为
→ 广告平台形成兴趣画像
→ 媒体请求广告
→ 标签精准匹配
→ 媒体上报曝光/点击
→ 平台结算费用
```

核心特点：

- 电商、广告平台、新闻、图文流、短视频相互独立
- 不共享后台数据库，仅通过 HTTPS API 协作
- 系统管理员、广告投放商、广告位提供者三种角色
- 广告图片上传、广告审核、CPM/CPC 计费
- 商品一键创建广告
- 页面显示动态日期和时间
- 三个媒体站都使用真实图片和本地 MP4 视频

---

## 二、网站地址

| 网站 | 地址 |
|---|---|
| 电商站 | https://shop.sunhp.cn |
| 商家后台 | https://shop.sunhp.cn/merchant/login |
| 广告平台 | https://ad.sunhp.cn/login |
| 新闻媒体 | https://news.sunhp.cn |
| 图文信息流 | https://feed.sunhp.cn |
| 短视频站 | https://video.sunhp.cn |

---

## 三、演示账号

| 系统 | 账号 | 密码 | 用途 |
|---|---|---|---|
| 广告平台管理员 | admin | Admin123! | 会员、审核、兴趣档案 |
| 广告投放商 | advertiser | Advertiser123! | 新建广告、查看投放数据 |
| 新闻媒体提供者 | news_provider | Provider123! | 查看广告位和收益 |
| 图文流提供者 | feed_provider | Provider123! | 查看广告位和收益 |
| 视频站提供者 | video_provider | Provider123! | 查看广告位和收益 |
| 电商商家 | merchant | Merchant123! | 商品管理和一键创建广告 |

---

## 四、演示前检查

### 1. 确保 ECS 已启动

阿里云 ECS 状态应为“运行中”。

### 2. 检查五个服务

```bash
systemctl is-active nginx mysqld sunhp-shop sunhp-ad sunhp-news sunhp-feed sunhp-video
```

应全部显示 `active`。

### 3. 检查五个健康接口

```bash
curl https://shop.sunhp.cn/health
curl https://ad.sunhp.cn/health
curl https://news.sunhp.cn/health
curl https://feed.sunhp.cn/health
curl https://video.sunhp.cn/health
```

全部应返回 `status: ok`。

### 4. 浏览器准备

推荐使用**无痕窗口**，避免旧 Cookie 和缓存影响演示。

---

## 五、推荐答辩演示流程（约 8–12 分钟）

### 第 1 部分：介绍整体架构（1 分钟）

可以这样说明：

> 本项目有五套独立网站和数据库：电商站、广告平台、新闻站、图文流和短视频站。它们不直接连接对方数据库，电商通过行为 API 上报，媒体通过广告请求 API 获取广告，平台通过曝光和点击事件结算费用。

关键词：

```text
5 个站点
5 个数据库
API 隔离
匿名用户标识
兴趣标签匹配
CPM/CPC 结算
```

---

### 第 2 部分：电商站浏览商品（1–2 分钟）

打开：

```text
https://shop.sunhp.cn
```

展示内容：

1. 商品真实图片；
2. 商品分类和兴趣标签；
3. 点击“静界 Pro 主动降噪耳机”；
4. 页面显示：
   ```text
   本次浏览已实时上报广告平台，兴趣档案已更新
   ```

讲解：

> 这次浏览通过电商站后端实时上报给广告平台，不共享电商数据库。

---

### 第 3 部分：新闻站精准广告（1–2 分钟）

打开：

```text
https://news.sunhp.cn
```

展示：

- 页面动态日期和时间；
- 新闻真实图片；
- 顶部耳机广告；
- 广告上显示匹配兴趣：数码、耳机、降噪、蓝牙、通勤；
- 说明广告不是随机展示，而是由刚才的电商浏览行为匹配。

---

### 第 4 部分：图文流和视频站（1–2 分钟）

打开：

```text
https://feed.sunhp.cn
```

展示：

- 图文流真实图片；
- 信息流广告；
- 广告匹配结果。

打开：

```text
https://video.sunhp.cn
```

展示：

- 首页顶部真实 MP4 视频；
- 视频封面；
- 右侧精准广告；
- 页面动态日期和时间。

讲解：

> 三个媒体站使用同一个匿名用户标识请求广告，但不共享数据库。

---

### 第 5 部分：点击广告闭环（1 分钟）

点击媒体站耳机广告。

展示跳转链路：

```text
媒体站 /go/...
→ 广告平台记录点击
→ 跳转 https://shop.sunhp.cn/product/1
```

讲解：

> 媒体上报点击后，平台按 CPC/CPM 规则记录费用。

---

### 第 6 部分：广告主后台（1–2 分钟）

打开：

```text
https://ad.sunhp.cn/login
```

登录：

```text
advertiser / Advertiser123!
```

展示：

- 广告计划；
- ACTIVE / PENDING 状态；
- 曝光；
- 点击；
- CTR；
- 预算消耗。

讲解：

> 广告投放商属于电商会员，可以查看自己投放的数据。

---

### 第 7 部分：广告审核（1 分钟）

先退出广告主，登录：

```text
admin / Admin123!
``

进入：

```text
广告审核
```

找到：

```text
森眠记忆枕睡眠计划
```

展示：

- PENDING 状态；
- 广告图片；
- 标题、描述、预算、出价；
- 兴趣标签；
- 通过/驳回按钮。

讲解：

> 新建广告必须由管理员审核，PENDING 状态不会投放，只有审核通过变为 ACTIVE 后才进入匹配池。

---

### 第 8 部分：商品一键创建广告（1–2 分钟）

打开商家后台：

```text
https://shop.sunhp.cn/merchant/login
```

登录：

```text
merchant / Merchant123!
```

点击某个商品的：

```text
创建广告
```

展示：

- 自动跳转广告平台；
- 自动带入商品名称；
- 自动带入商品描述；
- 自动带入兴趣标签；
- 自动带入落地页；
- 自动带入商品图片。

继续演示：

1. 上传一张广告图片；
2. 页面显示图片预览；
3. 填写预算和出价；
4. 提交审核；
5. 登录管理员审核；
6. 审核通过后变为 ACTIVE。

讲解：

> 电商站负责商品和行为，广告平台负责素材审核和投放，二者仍然通过 API 和跳转协作，不共享数据库。

---

### 第 9 部分：媒体收益（1 分钟）

退出管理员，登录：

```text
news_provider / Provider123!
```

展示：

- 广告位；
- 有效曝光；
- 有效点击；
- 预估媒体收益。

讲解：

> 平台根据媒体上报的曝光和点击记录预算消耗与媒体收益。

---

### 第 10 部分：总结（1 分钟）

总结四个核心点：

1. **独立**：5 个站点、5 个数据库；
2. **精准**：电商兴趣标签驱动媒体广告匹配；
3. **闭环**：浏览、广告请求、曝光、点击、结算；
4. **角色完整**：管理员、广告主、媒体提供者。

---

## 六、备用演示方案

### 新闻站没有广告

1. 用新的无痕窗口；
2. 先访问 `https://shop.sunhp.cn/product/1`；
3. 等待行为上报成功；
4. 再访问 `https://news.sunhp.cn`；
5. 按 `Ctrl + F5` 刷新。

### 显示 API Key 无效

```bash
cd /www/wwwroot/sunhp-ad-ecosystem
.venv/bin/python scripts/sync_api_keys.py
systemctl restart sunhp-ad sunhp-shop sunhp-news sunhp-feed sunhp-video
```

### 广告平台 502

```bash
systemctl restart sunhp-ad
systemctl status sunhp-ad --no-pager -l
journalctl -u sunhp-ad -n 100 --no-pager
```

### 电商站 500

```bash
systemctl restart sunhp-shop
journalctl -u sunhp-shop -n 100 --no-pager
```

### 图片或视频不显示

```bash
chown -R www:www /www/wwwroot/sunhp-ad-ecosystem
chmod -R u+rwX,go+rX /www/wwwroot/sunhp-ad-ecosystem
systemctl restart sunhp-shop sunhp-ad sunhp-news sunhp-feed sunhp-video
```

---

## 七、答辩常见问题

### 1. 为什么五个网站不共享数据库？

因为题目要求站点相互独立。共用数据库会导致媒体直接读取电商用户和商品数据。本项目使用五个数据库和五个账号，跨站只允许 HTTPS API。

### 2. 如何识别同一个用户？

使用 `.sunhp.cn` 父域下的匿名 Cookie `sunhp_ad_uid`，不包含姓名、手机号等个人信息。

### 3. 精准广告如何实现？

电商上报商品分类和标签，广告平台生成兴趣分数；媒体请求广告时，平台只返回标签与画像匹配、审核通过且预算可用的广告。

### 4. 如何结算？

- CPM：曝光费用 = 出价 ÷ 1000
- CPC：点击费用 = 出价
- 每次事件写入台账，重复事件通过请求令牌保证幂等。

### 5. 媒体能否伪造收益？

媒体需要自己的 API Key，且只能上报自己的广告请求。生产系统还应增加频控、反作弊和媒体质量评分。

---

## 八、最终检查清单

- [ ] ECS 运行中
- [ ] Nginx、MySQL、五个 Python 服务正常
- [ ] 五个公网健康接口正常
- [ ] 电商商品图片正常
- [ ] 新闻、图文流图片正常
- [ ] 视频可以播放
- [ ] 动态日期时间正常
- [ ] 管理员可打开广告审核
- [ ] 广告图片上传成功
- [ ] 商品一键创建广告正常
- [ ] 点击广告能回到商品页
- [ ] 后台账号都能登录
