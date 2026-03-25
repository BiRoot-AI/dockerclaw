# locale-pack instructions

## Purpose

Provide configurable locale, message language, timezone, and font-profile defaults for an agent.

## Install

- include `locale-pack` in the agent module set
- regenerate `modules.lock.json`
- regenerate build/runtime artifacts
- rebuild and restart the container if image or compose settings changed

## Reconfigure

- change locale-related inputs in the future lock/profile flow
- regenerate the lock and derived build/runtime artifacts
- restart the agent container

## Validate

- inspect `agents/<name>/workspace/.openclaw/locale.json`
- check `LANG`, `LANGUAGE`, `LC_ALL`, and `LC_MESSAGES` inside the container

## Files

- `agents/<name>/workspace/.openclaw/locale.json`

## Side Effects

- changes the default language environment for all processes started after module bootstrap
- current implementation target: Linux / Debian Bookworm / `dockerfile-current` or `dockerfile-minimum`
