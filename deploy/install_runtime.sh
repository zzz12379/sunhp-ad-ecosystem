#!/usr/bin/env bash
set -euo pipefail

APP_DIR="${APP_DIR:-/www/wwwroot/sunhp-ad-ecosystem}"
SERVICE_USER="${SERVICE_USER:-www}"
PYTHON_BIN="${PYTHON_BIN:-}"

if [[ "${EUID}" -ne 0 ]]; then
  echo "请使用 root 执行：sudo bash deploy/install_runtime.sh"
  exit 1
fi

if [[ ! -f "${APP_DIR}/requirements.txt" ]]; then
  echo "未找到项目：${APP_DIR}"
  exit 1
fi

if [[ ! -f "${APP_DIR}/.env" ]]; then
  echo "未找到 ${APP_DIR}/.env，请先从 .env.example 复制并填写生产配置。"
  exit 1
fi

if ! id "${SERVICE_USER}" >/dev/null 2>&1; then
  echo "服务器不存在用户 ${SERVICE_USER}。请修改 systemd 文件后重试，或创建该用户。"
  exit 1
fi

cd "${APP_DIR}"

if [[ -z "${PYTHON_BIN}" ]]; then
  for candidate in python3.12 python3.11 python3.10 python3; do
    if command -v "${candidate}" >/dev/null 2>&1; then
      PYTHON_BIN="$(command -v "${candidate}")"
      break
    fi
  done
fi

if [[ -z "${PYTHON_BIN}" ]]; then
  echo "未找到 Python。建议先安装 Python 3.11。"
  exit 1
fi

"${PYTHON_BIN}" -m venv .venv
.venv/bin/pip install --upgrade pip
.venv/bin/pip install -r requirements.txt

chown -R "${SERVICE_USER}:${SERVICE_USER}" "${APP_DIR}"
chmod 600 "${APP_DIR}/.env"

install -m 644 deploy/systemd/sunhp-*.service /etc/systemd/system/
systemctl daemon-reload
systemctl enable --now sunhp-shop sunhp-ad sunhp-news sunhp-feed sunhp-video

sleep 2
for port in 5101 5102 5103 5104 5105; do
  echo "--- 127.0.0.1:${port}/health ---"
  curl --fail --silent --show-error "http://127.0.0.1:${port}/health" || true
  echo
done

echo "部署完成。检查失败时执行：journalctl -u sunhp-ad -n 100 --no-pager"
