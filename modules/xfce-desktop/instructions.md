# xfce-desktop instructions

## Purpose

Provide Xvfb, XFCE, VNC, and noVNC inside the agent container.

## Install

- include `xfce-desktop` in the agent module set
- regenerate `modules.lock.json`
- regenerate build artifacts if needed
- rebuild and restart the container

## Validate

- inspect `agents/<name>/workspace/.openclaw/desktop.json`
- check container display services are running
- open the noVNC URL from `access.txt`

## Files

- `agents/<name>/workspace/.openclaw/desktop.json`
- `/tmp/xvfb.log`
- `/tmp/x11vnc.log`
- `/tmp/novnc.log`

## Platform Notes

- Current implementation target: Linux / Debian Bookworm / `dockerfile-current` or `dockerfile-minimum`
