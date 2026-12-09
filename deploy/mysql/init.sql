-- SunHP 五站点独立数据库初始化
-- 执行前把 CHANGE_ME_* 全部替换成不同的强密码，并与 .env 保持一致。
-- 不要复用同一 MySQL 账号访问多个站点数据库。

CREATE DATABASE IF NOT EXISTS sunhp_shop  CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE DATABASE IF NOT EXISTS sunhp_ad    CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE DATABASE IF NOT EXISTS sunhp_news  CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE DATABASE IF NOT EXISTS sunhp_feed  CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE DATABASE IF NOT EXISTS sunhp_video CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;

CREATE USER IF NOT EXISTS 'sunhp_shop'@'127.0.0.1'  IDENTIFIED BY 'CHANGE_ME_SHOP_PASSWORD';
CREATE USER IF NOT EXISTS 'sunhp_ad'@'127.0.0.1'    IDENTIFIED BY 'CHANGE_ME_AD_PASSWORD';
CREATE USER IF NOT EXISTS 'sunhp_news'@'127.0.0.1'  IDENTIFIED BY 'CHANGE_ME_NEWS_PASSWORD';
CREATE USER IF NOT EXISTS 'sunhp_feed'@'127.0.0.1'  IDENTIFIED BY 'CHANGE_ME_FEED_PASSWORD';
CREATE USER IF NOT EXISTS 'sunhp_video'@'127.0.0.1' IDENTIFIED BY 'CHANGE_ME_VIDEO_PASSWORD';

-- 每个账号只授予自己的 schemas。不要 GRANT ALL ON *.*，也不要授予跨库权限。
GRANT ALL PRIVILEGES ON sunhp_shop.*  TO 'sunhp_shop'@'127.0.0.1';
GRANT ALL PRIVILEGES ON sunhp_ad.*    TO 'sunhp_ad'@'127.0.0.1';
GRANT ALL PRIVILEGES ON sunhp_news.*  TO 'sunhp_news'@'127.0.0.1';
GRANT ALL PRIVILEGES ON sunhp_feed.*  TO 'sunhp_feed'@'127.0.0.1';
GRANT ALL PRIVILEGES ON sunhp_video.* TO 'sunhp_video'@'127.0.0.1';

FLUSH PRIVILEGES;
