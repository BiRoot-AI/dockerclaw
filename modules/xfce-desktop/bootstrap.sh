#!/usr/bin/env bash

dockerclaw_xfce_desktop_bootstrap() {
  cat > /workspace/.openclaw/desktop.json <<EOF
{
  "agent": "${AGENT_NAME}",
  "status": "active",
  "display": ":99",
  "novnc_port": ${NOVNC_PORT},
  "vnc_port": ${VNC_PORT}
}
EOF

  if [ -z "${DISPLAY:-}" ]; then
    export DISPLAY=:99
    if ! xdpyinfo -display :99 >/dev/null 2>&1; then
      rm -f /tmp/.X99-lock
      Xvfb :99 -screen 0 1440x900x24 -ac -nolisten tcp >/tmp/xvfb.log 2>&1 &
    fi
  fi

  for _ in $(seq 1 30); do
    if xdpyinfo -display "${DISPLAY}" >/dev/null 2>&1; then
      break
    fi
    sleep 1
  done

  dbus-daemon --session --address=unix:path="${XDG_RUNTIME_DIR}/bus" --fork --print-address >/tmp/dbus-address.log 2>/tmp/dbus.log
  export DBUS_SESSION_BUS_ADDRESS="unix:path=${XDG_RUNTIME_DIR}/bus"

  cat > "${HOME_DIR}/Desktop/OpenClaw UI.desktop" <<EOF
[Desktop Entry]
Version=1.0
Type=Link
Name=OpenClaw UI
URL=http://127.0.0.1:${PUBLIC_PORT}
Icon=web-browser
EOF

  cat > "${HOME_DIR}/Desktop/Workspace.desktop" <<EOF
[Desktop Entry]
Version=1.0
Type=Link
Name=Workspace
URL=file:///workspace
Icon=folder
EOF

  startxfce4 >/tmp/xfce.log 2>&1 &
  x11vnc -display "${DISPLAY}" -forever -shared -nopw -rfbport "${VNC_PORT}" >/tmp/x11vnc.log 2>&1 &
  websockify --web=/usr/share/novnc/ "${NOVNC_PORT}" localhost:"${VNC_PORT}" >/tmp/novnc.log 2>&1 &
}
