#!/usr/bin/env bash
set -euo pipefail

BASE_DOMAIN="${BASE_DOMAIN:-sunhp.cn}"

for site in shop ad news feed video; do
  url="https://${site}.${BASE_DOMAIN}/health"
  printf '%-38s' "${url}"
  code="$(curl -k -sS -o /tmp/shp-health.json -w '%{http_code}' "${url}" || true)"
  if [[ "${code}" == "200" ]]; then
    echo " OK $(cat /tmp/shp-health.json)"
  else
    echo " FAILED http=${code}"
  fi
done

echo
echo "如果 HTTPS 全部失败，先检查 Nginx、SSL 和 systemd 服务。"
