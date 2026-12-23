#!/bin/sh
# Linux 无桌面端快速初始化脚本：安装依赖、生成 .env（含局域网密码与规则令牌）、输出启动与 FlClash 配对指引。
# 用法：
#   ./deploy/linux/setup-headless.sh [选项]
# 选项：
#   --controller URL   Mihomo / FlClash 控制器 WebSocket 地址（默认 ws://127.0.0.1:9090/connections）
#   --secret SECRET    外部控制器密钥（默认留空）
#   --lan-ip IP|auto   局域网监听 IPv4 地址或 auto（默认 auto）
#   --port PORT        看板端口（默认 18765）
#   --hosts LIST       额外允许的 Host 头，逗号分隔（如 router.local）
#   --skip-deps        跳过虚拟环境与依赖安装
set -eu

ROOT=$(cd "$(dirname "$0")/../.." && pwd)
CONTROLLER="ws://127.0.0.1:9090/connections"
SECRET=""
LAN_IP="auto"
PORT="18765"
ALLOWED_HOSTS=""
SKIP_DEPS=0

while [ $# -gt 0 ]; do
  case "$1" in
    --controller) CONTROLLER="${2:?--controller 需要参数}"; shift 2 ;;
    --secret) SECRET="${2:?--secret 需要参数}"; shift 2 ;;
    --lan-ip) LAN_IP="${2:?--lan-ip 需要参数}"; shift 2 ;;
    --port) PORT="${2:?--port 需要参数}"; shift 2 ;;
    --hosts) ALLOWED_HOSTS="${2:?--hosts 需要参数}"; shift 2 ;;
    --skip-deps) SKIP_DEPS=1; shift ;;
    -h|--help)
      sed -n '2,12p' "$0" | sed 's/^# \{0,1\}//'
      exit 0
      ;;
    *)
      echo "未知参数: $1" >&2
      exit 2
      ;;
  esac
done

case "$PORT" in
  ''|*[!0-9]*) echo "!! 端口必须是数字: $PORT" >&2; exit 2 ;;
esac

cd "$ROOT"

PYTHON_BIN=$(command -v python3 || true)
if [ -z "$PYTHON_BIN" ]; then
  echo "!! 未找到 python3（需要 Python 3.11+）" >&2
  exit 1
fi
"$PYTHON_BIN" -c "import sys; raise SystemExit(0 if sys.version_info >= (3, 11) else 1)" || {
  echo "!! 需要 Python 3.11+，当前版本：$("$PYTHON_BIN" --version)" >&2
  exit 1
}

if [ "$SKIP_DEPS" -eq 0 ]; then
  if command -v uv >/dev/null 2>&1; then
    echo "==> 使用 uv 创建虚拟环境并安装依赖"
    [ -d .venv ] || uv venv .venv
    uv pip install --python .venv/bin/python -r requirements.txt
  else
    echo "==> 使用 python3 -m venv 创建虚拟环境并安装依赖"
    [ -d .venv ] || "$PYTHON_BIN" -m venv .venv
    .venv/bin/python -m pip install -r requirements.txt
  fi
fi

mkdir -p "$ROOT/data"
chmod 700 "$ROOT/data"

gen_secret() {
  "$PYTHON_BIN" -c "import secrets; print(secrets.token_hex($1))"
}

CREATED_ENV=0
if [ ! -f "$ROOT/.env" ]; then
  LAN_PASSWORD=$(gen_secret 16)
  RULES_TOKEN=$(gen_secret 32)
  umask 077
  cat > "$ROOT/.env" <<EOF
MIHOMO_URL=$CONTROLLER
MIHOMO_SECRET=$SECRET
AUDITOR_PORT=$PORT
AUDITOR_DB=data/traffic.db
AUDITOR_LAN_IP=$LAN_IP
AUDITOR_LAN_PASSWORD=$LAN_PASSWORD
AUDITOR_ALLOWED_HOSTS=$ALLOWED_HOSTS
ROUTESIFT_RULES_TOKEN=$RULES_TOKEN
SHADOWROCKET_LOG_URL=
SHADOWROCKET_LOG_TZ=Asia/Singapore
SHADOWROCKET_MODULE_TOKEN=
EOF
  chmod 600 "$ROOT/.env"
  CREATED_ENV=1
  echo "==> 已生成 $ROOT/.env（权限 600）"
else
  echo "==> 已存在 $ROOT/.env，保持原有配置不变"
fi

PY_RUN="$PYTHON_BIN"
[ -x "$ROOT/.venv/bin/python" ] && PY_RUN="$ROOT/.venv/bin/python"

echo ""
echo "==> 启动前校验"
if [ -x "$ROOT/.venv/bin/python" ]; then
  "$PY_RUN" -c "import routesift.config as c; print('控制器:', c.controller_url()); print('局域网监听:', c.LAN_HOST or '未启用'); print('规则令牌:', '已启用' if c.MIHOMO_RULES_PREFIX else '未启用')"
else
  echo "（已跳过配置导入校验：未创建 .venv）"
fi

echo ""
echo "==> 下一步"
if [ "$CREATED_ENV" -eq 1 ]; then
  echo "局域网登录账号: routesift"
  echo "局域网登录密码: $LAN_PASSWORD"
  echo "（请妥善保存，密码已写入 .env）"
  echo ""
fi
echo "1. 前台测试运行："
echo "   $ROOT/.venv/bin/python -m routesift"
echo "2. 在局域网浏览器打开：http://<本机局域网IP>:$PORT"
echo "3. 打开看板「规则管理 → 局域网配对」，下载 FlClash 局域网脚本或 Mihomo 内核规则。"
echo "4. 安装开机自启 systemd 系统服务（无桌面环境可用）："
echo "   参考 deploy/linux/routesift.service 与 deploy/linux/mihomo.service"
echo "   详细说明见 docs/linux-headless.md"
