#!/usr/bin/env bash
set -euo pipefail

AGENT_NAME="${1:-agent}"
CONFIG_DIR="/config"
DATA_DIR="/data"
HOME_DIR="${DATA_DIR}/home/openclaw"
OPENCLAW_DIR="${HOME_DIR}/.openclaw"
LEGACY_OPENCLAW_DIR="${DATA_DIR}/.openclaw"

mkdir -p "${OPENCLAW_DIR}" "${OPENCLAW_DIR}/agents/main/agent" "${HOME_DIR}" "${HOME_DIR}/Downloads" "${HOME_DIR}/.config" "${HOME_DIR}/.cache" "${HOME_DIR}/.local/state" /workspace

if [ -d "${LEGACY_OPENCLAW_DIR}" ] && [ ! -e "${OPENCLAW_DIR}/.migrated-from-legacy" ]; then
  cp -R "${LEGACY_OPENCLAW_DIR}/." "${OPENCLAW_DIR}/" 2>/dev/null || true
  touch "${OPENCLAW_DIR}/.migrated-from-legacy"
fi

if [ -f "${CONFIG_DIR}/openclaw.json" ]; then
  if [ ! -f "${OPENCLAW_DIR}/openclaw.json" ]; then
    python3 - <<'PY' "${CONFIG_DIR}/openclaw.json" "${OPENCLAW_DIR}/openclaw.json"
import os
import re
import sys

src, dst = sys.argv[1], sys.argv[2]
text = open(src, "r", encoding="utf-8").read()

def replace(match):
    key = match.group(1)
    return os.environ.get(key, "")

text = re.sub(r"\$\{([A-Z0-9_]+)\}", replace, text)
open(dst, "w", encoding="utf-8").write(text)
PY
  fi
fi

if [ -f "${CONFIG_DIR}/agent.md" ]; then
  cp "${CONFIG_DIR}/agent.md" "${OPENCLAW_DIR}/agents/main/agent/AGENTS.md"
fi

export HOME="${HOME_DIR}"
export OPENCLAW_HOME="${HOME_DIR}"
export AGENT_NAME
export OPENCLAW_BROWSER_NO_SANDBOX="${OPENCLAW_BROWSER_NO_SANDBOX:-1}"
export XDG_CONFIG_HOME="${XDG_CONFIG_HOME:-${HOME_DIR}/.config}"
export XDG_CACHE_HOME="${XDG_CACHE_HOME:-${HOME_DIR}/.cache}"
export XDG_STATE_HOME="${XDG_STATE_HOME:-${HOME_DIR}/.local/state}"
export XDG_RUNTIME_DIR="${XDG_RUNTIME_DIR:-/tmp/openclaw-runtime}"

mkdir -p "${XDG_RUNTIME_DIR}" "${HOME_DIR}/Desktop" "${HOME_DIR}/.config/autostart"
chmod 700 "${XDG_RUNTIME_DIR}"

PUBLIC_PORT="${OPENCLAW_PORT:-3000}"
GATEWAY_PORT="${OPENCLAW_INTERNAL_PORT:-3100}"
NOVNC_PORT="${OPENCLAW_NOVNC_PORT:-6080}"
VNC_PORT="${OPENCLAW_VNC_PORT:-5900}"
HOST_WEB_PORT="${OPENCLAW_HOST_WEB_PORT:-${PUBLIC_PORT}}"
GOOGLE_DRIVE_ENABLE="${OPENCLAW_GOOGLE_DRIVE_ENABLE:-0}"
GOOGLE_DRIVE_REMOTE="${OPENCLAW_GOOGLE_DRIVE_REMOTE:-gdrive:}"
GOOGLE_DRIVE_PATH="${OPENCLAW_GOOGLE_DRIVE_PATH:-/mnt/google_drive}"
GOOGLE_DRIVE_MODE="${OPENCLAW_GOOGLE_DRIVE_MODE:-mount}"
GOOGLE_DRIVE_PARENT="$(dirname "${GOOGLE_DRIVE_PATH}")"
RCLONE_CONFIG_PATH="${OPENCLAW_RCLONE_CONFIG_PATH:-${HOME_DIR}/.config/rclone/rclone.conf}"
RCLONE_AUTH_PORT="${OPENCLAW_RCLONE_AUTH_PORT:-53682}"
RCLONE_AUTH_PROXY_PORT="${OPENCLAW_RCLONE_AUTH_PROXY_PORT:-53683}"
RCLONE_AUTH_HOST_PORT="${OPENCLAW_RCLONE_AUTH_HOST_PORT:-${RCLONE_AUTH_PORT}}"
MODULES_LOCK_PATH="/config/modules.lock.json"

echo "Starting OpenClaw agent '${AGENT_NAME}'"
echo "Config: ${OPENCLAW_DIR}/openclaw.json"
echo "Workspace: /workspace"
echo "Host bridge: ${OPENCLAW_HOST_BRIDGE_URL:-unset}"
echo "Gateway port: ${GATEWAY_PORT} (loopback), public port: ${PUBLIC_PORT}"
echo "GUI ports: noVNC ${NOVNC_PORT}, VNC ${VNC_PORT}"

mkdir -p /workspace/.openclaw
cat > /workspace/.openclaw/access.json <<EOF
{
  "agent": "${AGENT_NAME}",
  "openclaw_ui": "http://127.0.0.1:${HOST_WEB_PORT}",
  "novnc": "http://127.0.0.1:${NOVNC_PORT}/vnc.html?autoconnect=1&resize=scale",
  "novnc_basic": "http://127.0.0.1:${NOVNC_PORT}/vnc.html",
  "vnc_port": ${VNC_PORT},
  "rclone_oauth_callback": "http://127.0.0.1:${RCLONE_AUTH_HOST_PORT}"
}
EOF

cat > /workspace/.openclaw/access.txt <<EOF
agent=${AGENT_NAME}
openclaw_ui=http://127.0.0.1:${HOST_WEB_PORT}
novnc=http://127.0.0.1:${NOVNC_PORT}/vnc.html?autoconnect=1&resize=scale
novnc_basic=http://127.0.0.1:${NOVNC_PORT}/vnc.html
vnc_port=${VNC_PORT}
rclone_oauth_callback=http://127.0.0.1:${RCLONE_AUTH_HOST_PORT}
EOF

mkdir -p "${GOOGLE_DRIVE_PARENT}"
socat TCP-LISTEN:"${RCLONE_AUTH_PROXY_PORT}",fork,reuseaddr,bind=0.0.0.0 TCP:127.0.0.1:"${RCLONE_AUTH_PORT}" >/tmp/rclone-auth-proxy.log 2>&1 &

run_module_hook() {
  local module_name="$1"
  local module_dir="/app/modules/${module_name}"
  local script_path="${module_dir}/bootstrap.sh"
  local function_name="dockerclaw_${module_name//-/_}_bootstrap"

  if [ ! -f "${script_path}" ]; then
    echo "Skipping module '${module_name}': missing ${script_path}"
    return
  fi

  # shellcheck source=/dev/null
  . "${script_path}"
  if command -v "${function_name}" >/dev/null 2>&1; then
    echo "Running module hook: ${module_name}"
    "${function_name}"
  else
    echo "Skipping module '${module_name}': missing function ${function_name}"
  fi
}

MODULE_BOOTSTRAP_ORDER="$(python3 - <<'PY' "${MODULES_LOCK_PATH}" 2>/dev/null || true
import json, sys
from pathlib import Path
path = Path(sys.argv[1])
if not path.is_file():
    raise SystemExit(0)
payload = json.loads(path.read_text(encoding='utf-8'))
for item in payload.get('runtime', {}).get('bootstrap_order', []):
    if isinstance(item, str) and item:
        print(item)
PY
)"

if [ -n "${MODULE_BOOTSTRAP_ORDER}" ]; then
  while IFS= read -r module_name; do
    [ -n "${module_name}" ] && run_module_hook "${module_name}"
  done <<EOF
${MODULE_BOOTSTRAP_ORDER}
EOF
else
  if [ -f /app/modules/xfce-desktop/bootstrap.sh ]; then
    run_module_hook "xfce-desktop"
  fi
  if [ -f /app/modules/google-drive-mount/bootstrap.sh ]; then
    run_module_hook "google-drive-mount"
  fi
fi

if [ "${OPENCLAW_BIND_MODE:-loopback}" = "loopback" ]; then
  socat TCP-LISTEN:"${PUBLIC_PORT}",fork,reuseaddr,bind=0.0.0.0 TCP:127.0.0.1:"${GATEWAY_PORT}" &
fi

cmd=(openclaw gateway --allow-unconfigured --bind "${OPENCLAW_BIND_MODE:-loopback}" --port "${GATEWAY_PORT}")

if [ -n "${OPENCLAW_GATEWAY_TOKEN:-}" ]; then
  cmd+=(--auth token --token "${OPENCLAW_GATEWAY_TOKEN}")
  echo "Gateway auth: token"
else
  cmd+=(--auth none)
  echo "Gateway auth: none"
fi

"${cmd[@]}" &
gateway_pid=$!

if [ "${OPENCLAW_BROWSER_AUTOSTART:-0}" = "1" ]; then
  echo "Waiting for gateway before starting browser..."
  for _ in $(seq 1 30); do
    if curl -sf "http://127.0.0.1:${PUBLIC_PORT}/" >/dev/null 2>&1; then
      break
    fi
    sleep 1
  done

  echo "Starting Chromium for ${AGENT_NAME}..."
  rm -f "${OPENCLAW_DIR}/browser/openclaw/Singleton"* "${OPENCLAW_DIR}/browser/openclaw/user-data/Singleton"* 2>/dev/null || true
  HOME="${HOME_DIR}" OPENCLAW_HOME="${HOME_DIR}" openclaw browser start \
    --token "${OPENCLAW_GATEWAY_TOKEN:-}" \
    --url "ws://127.0.0.1:${GATEWAY_PORT}" >/tmp/browser-start.log 2>&1 || {
      echo "Browser autostart failed; see /tmp/browser-start.log"
    }
fi

wait "${gateway_pid}"
