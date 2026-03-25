# google-drive-mount instructions

## Purpose

Mount selected Google Drive roots into the agent container at `/mnt/google_drive`
using `rclone mount`, while exposing a convenience symlink at `/workspace/GoogleDrive`.

## Prerequisites

- The agent container includes `rclone`, `fuse3`, and `fusermount3`
- The agent compose service exposes `/dev/fuse` and required capabilities
- The module is enabled for the target agent

## Install

- Ensure the module runtime requirements are present in the image and compose config
- Build or rebuild the target agent container

## Configure

- Run `scripts/google-drive-auth.sh`
- Select one or more agents
- If no valid token exists, complete Google OAuth
- Select `My Drive` and/or one or more `Team Drives`
- Save and allow the script to restart the target container

## Reconfigure

- Re-run `scripts/google-drive-auth.sh`
- If the token is still valid, the script skips reauthorization
- Already enabled drive roots should be preselected
- Add or remove roots, save, and let the script restart the container
- If the token is expired, reauthorize and then continue with selection

## Validate

- Check status:
  - `agents/<name>/workspace/.openclaw/google-drive.json`
- Check selected roots:
  - `agents/<name>/workspace/.openclaw/google-drive-remotes.json`
- Enter the container and verify mount path:
  - `ls /mnt/google_drive`
- Verify convenience symlink:
  - `ls -l /workspace/GoogleDrive`

## Troubleshoot

- OAuth/config issues:
  - inspect `agents/<name>/data/home/openclaw/.config/rclone/rclone.conf`
- Runtime status:
  - inspect `agents/<name>/workspace/.openclaw/google-drive.json`
- Mount startup log inside container:
  - `/tmp/google-drive-mount.log`
- Remote visibility check inside container:
  - `/tmp/google-drive-check.log`

## Files

- Runtime mount path:
  - `/mnt/google_drive`
- Workspace symlink:
  - `/workspace/GoogleDrive`
- Status file:
  - `agents/<name>/workspace/.openclaw/google-drive.json`
- Selected roots metadata:
  - `agents/<name>/workspace/.openclaw/google-drive-remotes.json`
- rclone config:
  - `agents/<name>/data/home/openclaw/.config/rclone/rclone.conf`

## Side Effects

- The target agent container is restarted after configuration changes
- The module requires FUSE-related runtime privileges in the container
- No full local copy sync is performed; files are streamed on demand
- Current implementation target: Linux / Debian Bookworm / `dockerfile-current` or `dockerfile-minimum`

## Rollback

- Re-run `scripts/google-drive-auth.sh` and deselect all roots, or disable the module for the agent
- Restart the agent container
- If needed, remove the convenience symlink and module env/config wiring in the agent composition
