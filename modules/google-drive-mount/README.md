# google-drive-mount

This DockerClaw module mounts selected Google Drive roots into `/mnt/google_drive`
with `rclone mount` and exposes a workspace convenience symlink at
`/workspace/GoogleDrive`.

Behavior:

- first run: authorize, choose roots, restart container
- re-run: reuse valid token, preselect current roots, allow add/remove, restart
- expired token: reauthorize, then continue selection flow
- runtime mode: mount only, no full-copy sync

Primary files:

- `module.json`
- `resources.json`
- `runtime.json`
- `bootstrap.sh`
- `instructions.md`
- `compose.fragment.yaml`

Operator entrypoint:

- `scripts/google-drive-auth.sh`
