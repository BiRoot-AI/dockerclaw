#!/usr/bin/env bash

dockerclaw_google_drive_mount_bootstrap() {
  local mount_log="/tmp/google-drive-mount.log"

  rm -rf /workspace/GoogleDrive
  ln -s "${GOOGLE_DRIVE_PATH}" /workspace/GoogleDrive
  mkdir -p "${GOOGLE_DRIVE_PARENT}"

  dockerclaw_google_drive_write_status() {
    local status="$1"
    local message="$2"
    cat > /workspace/.openclaw/google-drive.json <<EOF
{
  "agent": "${AGENT_NAME}",
  "enabled": ${GOOGLE_DRIVE_ENABLE},
  "remote": "${GOOGLE_DRIVE_REMOTE}",
  "path": "${GOOGLE_DRIVE_PATH}",
  "mode": "${GOOGLE_DRIVE_MODE}",
  "status": "${status}",
  "message": "${message}"
}
EOF
  }

  if [ "${GOOGLE_DRIVE_ENABLE}" != "1" ]; then
    dockerclaw_google_drive_write_status "disabled" "Google Drive mount is disabled for this agent."
    return
  fi

  if [ ! -f "${RCLONE_CONFIG_PATH}" ] || ! grep -q '^\[gdrive\]' "${RCLONE_CONFIG_PATH}" || ! grep -q '^token = ' "${RCLONE_CONFIG_PATH}"; then
    cat > "${GOOGLE_DRIVE_PARENT}/google_drive.README.txt" <<EOF
Google Drive is configured to use rclone, but OAuth is not finished yet.

Expected config file:
${RCLONE_CONFIG_PATH}

Complete rclone authorization for remote ${GOOGLE_DRIVE_REMOTE} and restart the container.
EOF
    dockerclaw_google_drive_write_status "needs_auth" "rclone config exists but Google Drive OAuth token is missing."
    return
  fi

  rm -f "${GOOGLE_DRIVE_PARENT}/google_drive.README.txt"
  mkdir -p "${GOOGLE_DRIVE_PATH}"

  if [ "${GOOGLE_DRIVE_MODE}" != "mount" ]; then
    dockerclaw_google_drive_write_status "misconfigured" "Only mount mode is supported. Update OPENCLAW_GOOGLE_DRIVE_MODE to mount."
    return
  fi

  if [ ! -e /dev/fuse ]; then
    dockerclaw_google_drive_write_status "mount_unavailable" "rclone mount requires /dev/fuse, but this container does not have FUSE support."
    return
  fi

  if rclone lsf "${GOOGLE_DRIVE_REMOTE}" --config "${RCLONE_CONFIG_PATH}" --max-depth 1 >/tmp/google-drive-check.log 2>&1; then
    if rclone mount "${GOOGLE_DRIVE_REMOTE}" "${GOOGLE_DRIVE_PATH}" --config "${RCLONE_CONFIG_PATH}" --daemon --dir-cache-time 10m --poll-interval 30s --vfs-cache-mode off --log-file "${mount_log}" --log-level INFO; then
      dockerclaw_google_drive_write_status "mounted" "rclone mount is active. Files are streamed on demand without a full local copy."
    else
      dockerclaw_google_drive_write_status "mount_failed" "rclone mount failed. Check /tmp/google-drive-mount.log for details."
    fi
  else
    dockerclaw_google_drive_write_status "auth_error" "rclone could not access the configured remote. Check /tmp/google-drive-check.log."
  fi
}
