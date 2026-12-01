#!/bin/sh
# RouteSift 重新部署：同步依赖、语法检查、冒烟测试，然后重启 launchd 服务。
# 用法：./deploy/redeploy.sh [--skip-deps]
set -eu

ROOT=$(cd "$(dirname "$0")/.." && pwd)
LABEL=com.flclash.auditor
PLIST="$HOME/Library/LaunchAgents/$LABEL.plist"
PORT=$(sed -n 's/^AUDITOR_PORT=//p' "$ROOT/.env" 2>/dev/null | tail -1)
PORT=${PORT:-18765}
URL="http://127.0.0.1:$PORT"
SKIP_DEPS=0
[ "${1:-}" = "--skip-deps" ] && SKIP_DEPS=1

cd "$ROOT"

if [ "$SKIP_DEPS" -eq 0 ]; then
  echo "==> 同步依赖"
  .venv/bin/python -m pip install --quiet -r requirements.txt
else
  echo "==> 跳过依赖同步（--skip-deps）"
fi

echo "==> 语法检查"
.venv/bin/python -c "import routesift.app"

if [ ! -f "$PLIST" ]; then
  echo "!! 未找到 $PLIST，请先执行部署步骤安装 launchd 服务" >&2
  exit 1
fi

echo "==> 重启 $LABEL"
launchctl kickstart -k "gui/$(id -u)/$LABEL"

# 重启需要等内核重新监听端口，旧版本首次启动曾耗时约 10 秒。
echo "==> 等待 $URL 就绪"
ready=0
for _ in $(seq 1 30); do
  if [ "$(curl -s -o /dev/null -w '%{http_code}' -m 1 "$URL/api/status" 2>/dev/null)" = "200" ]; then
    ready=1
    break
  fi
  sleep 1
done
if [ "$ready" -eq 0 ]; then
  echo "!! 30 秒内未就绪，最近日志：" >&2
  tail -20 "$ROOT/data/auditor.log" >&2
  exit 1
fi

echo "==> 冒烟测试"
status=$(curl -s -m 5 "$URL/api/status")
echo "$status"
for path in / /api/report /rules/my-keep-proxy.yaml /rules/flclash-override.js; do
  code=$(curl -s -o /dev/null -w '%{http_code}' -m 8 "$URL$path")
  printf '    %-28s %s\n' "$path" "$code"
  [ "$code" = "200" ] || { echo "!! $path 返回 $code" >&2; exit 1; }
done

case "$status" in
  *'"connected":true'*) echo "==> 完成：已连接 Mihomo 控制器" ;;
  *) echo "==> 服务已启动，但尚未连接控制器（客户端重启或端口变更时会短暂出现）" ;;
esac