# 上传到 GitHub 的步骤

## 安全注意事项

建议先创建 **Private 私有仓库**。

原因：

- 项目中包含演示账号和部署说明
- 线上服务器目前使用演示密码
- 公开仓库会让任何人都能看到后台入口和账号说明

如果必须公开仓库，请先：

1. 修改线上管理员、广告主、商家和媒体账号密码
2. 替换 API Key 和 SECRET_KEY
3. 修改文档中的演示密码

以下内容不会上传：

- `.env`
- `data/`
- `.venv/`
- `__pycache__/`
- 本地备份压缩包

---

## 1. 在 GitHub 创建仓库

打开 GitHub：

1. New repository
2. Repository name 填写：
   ```text
   sunhp-ad-ecosystem
   ```
3. 选择 Private
4. 不要勾选自动创建 README、.gitignore 或 License
5. 点击 Create repository

---

## 2. 在 Windows PowerShell 配置 Git

打开 PowerShell：

```powershell
git config --global user.name "你的 GitHub 用户名"
git config --global user.email "你的 GitHub 邮箱"
```

检查：

```powershell
git --version
```

---

## 3. 进入项目目录

```powershell
cd "C:\Users\sunle\Documents\Codex\2026-11-25\https-platform-deepseek-com-https-platform-2\outputs\sunhp-ad-ecosystem"
```

---

## 4. 初始化 Git

```powershell
git init
```

---

## 5. 检查即将上传的文件

```powershell
git status --short
```

确认输出中没有：

```text
.env
data/
.venv/
__pycache__/
```

---

## 6. 添加文件

```powershell
git add .
```

再次检查：

```powershell
git status
```

---

## 7. 创建首次提交

```powershell
git commit -m "feat: complete multi-site ad ecosystem"
```

---

## 8. 设置主分支

```powershell
git branch -M main
```

---

## 9. 关联 GitHub 仓库

把 USERNAME 替换成你的 GitHub 用户名：

```powershell
git remote add origin https://github.com/USERNAME/sunhp-ad-ecosystem.git
```

检查：

```powershell
git remote -v
```

---

## 10. 推送到 GitHub

```powershell
git push -u origin main
```

第一次推送可能要求登录 GitHub。推荐使用：

- GitHub Desktop 登录
- Git Credential Manager 浏览器登录
- Personal Access Token

不要把 GitHub Token 发到聊天或提交到项目文件。

---

## 后续更新代码

以后修改项目后：

```powershell
git status
git add .
git commit -m "update: describe your change"
git push
```

---

## 如果仓库是公开的

请先确认：

- 线上演示密码已经不是文档中的默认密码
- `.env` 没有被提交
- 数据库备份没有上传
- 服务器 IP、面板端口和敏感运维信息不希望公开
