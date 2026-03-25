#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
MARKER_TEMPLATE_START="# >>> %s google drive remotes >>>"
MARKER_TEMPLATE_END="# <<< %s google drive remotes <<<"
PRESET_AGENTS=""
PRESET_DRIVES=""
TTY_OUT="/dev/stdout"

if tty -s; then
  TTY_OUT="/dev/tty"
fi

cd "${ROOT_DIR}"

while [ $# -gt 0 ]; do
  case "$1" in
    --agents)
      PRESET_AGENTS="${2:-}"
      shift 2
      ;;
    --drives)
      PRESET_DRIVES="${2:-}"
      shift 2
      ;;
    *)
      printf 'Unknown argument: %s\n' "$1" >&2
      exit 1
      ;;
  esac
done

list_agents() {
  python3 - <<'PY'
from pathlib import Path

base = Path('agents')
for path in sorted(base.iterdir()):
    if path.is_dir() and not path.name.startswith('.'):
        print(path.name)
PY
}

split_pipe_list() {
  python3 - <<'PY' "$1"
import sys

raw = sys.argv[1]
for item in raw.split('|'):
    item = item.strip()
    if item:
        print(item)
PY
}

current_selected_labels() {
  local agent="$1"
  local metadata_path="${ROOT_DIR}/agents/${agent}/workspace/.openclaw/google-drive-remotes.json"
  if [ ! -f "$metadata_path" ]; then
    return
  fi
  python3 - <<'PY' "$metadata_path"
from pathlib import Path
import json
import sys

payload = json.loads(Path(sys.argv[1]).read_text(encoding='utf-8'))
for item in payload.get('selected', []):
    name = item.get('name', '')
    if name == 'My Drive':
        print('My Drive (personal)')
    elif name:
        print(name)
PY
}

validate_selection() {
  local available_file="$1"
  local requested_file="$2"
  python3 - <<'PY' "$available_file" "$requested_file"
from pathlib import Path
import sys

available = [line for line in Path(sys.argv[1]).read_text(encoding='utf-8').splitlines() if line]
requested = [line for line in Path(sys.argv[2]).read_text(encoding='utf-8').splitlines() if line]
missing = [item for item in requested if item not in available]
if missing:
    print('Unknown selections: ' + ', '.join(missing), file=sys.stderr)
    raise SystemExit(1)
PY
}

prompt_multi_select() {
  local title="$1"
  local output_file="$2"
  local preset_file="$3"
  shift 3
  : >"$output_file"
  python3 - <<'PY' "$title" "$output_file" "$preset_file" "$@"
import os
import shutil
import sys
import termios
import tty
from pathlib import Path

title = sys.argv[1]
output_file = sys.argv[2]
preset_file = sys.argv[3]
items = sys.argv[4:]

if not items:
    raise SystemExit(1)

preset = set()
if preset_file and Path(preset_file).exists():
    preset = {line for line in Path(preset_file).read_text(encoding='utf-8').splitlines() if line}

selected = [item in preset for item in items]
cursor = 0
offset = 0
help_text = "Space toggle  Enter confirm  a toggle all  q cancel"

with open('/dev/tty', 'r+b', buffering=0) as tty_file:
    fd = tty_file.fileno()
    original = termios.tcgetattr(fd)

    def write(text: str) -> None:
        tty_file.write(text.replace('\n', '\r\n').encode('utf-8', 'replace'))

    def read_key() -> str:
        first = os.read(fd, 1)
        if not first:
            return 'q'
        if first == b'\x1b':
            second = os.read(fd, 1)
            if second != b'[':
                return 'esc'
            third = os.read(fd, 1)
            if third == b'A':
                return 'up'
            if third == b'B':
                return 'down'
            return 'esc'
        if first in (b'\r', b'\n'):
            return 'enter'
        if first == b' ':
            return 'space'
        return first.decode('utf-8', 'ignore').lower()

    def render() -> tuple[int, int]:
        cols, lines = shutil.get_terminal_size((80, 24))
        visible = max(1, lines - 4)
        current_offset = offset
        if cursor < offset:
            current_offset = cursor
        elif cursor >= offset + visible:
            current_offset = cursor - visible + 1

        write('\x1b[2J\x1b[H')
        write(title[: cols - 1] + '\n')
        write(help_text[: cols - 1] + '\n')
        for idx in range(current_offset, min(len(items), current_offset + visible)):
            marker = '[x]' if selected[idx] else '[ ]'
            prefix = '> ' if idx == cursor else '  '
            line = f'{prefix}{marker} {items[idx]}'
            write(line[: cols - 1] + '\n')
        write(f'Selected: {sum(selected)}/{len(items)}'.ljust(cols - 1))
        return current_offset, visible

    try:
        tty.setraw(fd)
        while True:
            offset, _ = render()
            key = read_key()
            if key in ('up', 'k'):
                cursor = (cursor - 1) % len(items)
            elif key in ('down', 'j'):
                cursor = (cursor + 1) % len(items)
            elif key == 'space':
                selected[cursor] = not selected[cursor]
            elif key == 'a':
                target = not all(selected)
                for i in range(len(selected)):
                    selected[i] = target
            elif key == 'enter':
                chosen = [item for item, flag in zip(items, selected) if flag]
                if chosen:
                    with open(output_file, 'w', encoding='utf-8') as fh:
                        fh.write('\n'.join(chosen) + '\n')
                    break
            elif key in ('q', 'esc'):
                raise SystemExit(1)
    finally:
        termios.tcsetattr(fd, termios.TCSADRAIN, original)
        write('\x1b[2J\x1b[H')
PY
}

ensure_base_config() {
  local agent="$1"
  local config_path="${ROOT_DIR}/agents/${agent}/data/home/openclaw/.config/rclone/rclone.conf"
  local marker_start
  local marker_end
  marker_start=$(printf "$MARKER_TEMPLATE_START" "$agent")
  marker_end=$(printf "$MARKER_TEMPLATE_END" "$agent")
  mkdir -p "$(dirname "$config_path")"
  python3 - <<'PY' "$config_path" "$marker_start" "$marker_end"
from pathlib import Path
import sys

config_path = Path(sys.argv[1])
marker_start = sys.argv[2]
marker_end = sys.argv[3]

text = config_path.read_text(encoding='utf-8') if config_path.exists() else ''
if '[gdrive]' not in text:
    if text and not text.endswith('\n'):
        text += '\n'
    text += '[gdrive]\n'
    text += 'type = drive\n'
    text += 'scope = drive\n\n'

if marker_start not in text:
    if text and not text.endswith('\n'):
        text += '\n'
    text += marker_start + '\n'
    text += '[gdrive_my_drive]\n'
    text += 'type = alias\n'
    text += 'remote = gdrive:\n\n'
    text += '[gdrive_all]\n'
    text += 'type = combine\n'
    text += 'upstreams = "My Drive=gdrive_my_drive:"\n'
    text += marker_end + '\n'

config_path.write_text(text, encoding='utf-8')
PY
}

copy_base_remote() {
  local source_agent="$1"
  local target_agent="$2"
  python3 - <<'PY' "$ROOT_DIR" "$source_agent" "$target_agent"
from pathlib import Path
import re
import sys

root = Path(sys.argv[1])
source_agent = sys.argv[2]
target_agent = sys.argv[3]

source = root / 'agents' / source_agent / 'data/home/openclaw/.config/rclone/rclone.conf'
target = root / 'agents' / target_agent / 'data/home/openclaw/.config/rclone/rclone.conf'

source_text = source.read_text(encoding='utf-8')
target_text = target.read_text(encoding='utf-8') if target.exists() else ''

match = re.search(r'^\[gdrive\]\n(?:.*\n)*?(?=^\[|\Z)', source_text, re.M)
if not match:
    raise SystemExit('Missing [gdrive] block in source config')

block = match.group(0)
pattern = re.compile(r'^\[gdrive\]\n(?:.*\n)*?(?=^\[|\Z)', re.M)
if pattern.search(target_text):
    target_text = pattern.sub(block, target_text, count=1)
else:
    if target_text and not target_text.endswith('\n'):
        target_text += '\n'
    target_text += block

target.write_text(target_text, encoding='utf-8')
PY
}

write_remote_config() {
  local agent="$1"
  local selected_json="$2"
  local config_path="${ROOT_DIR}/agents/${agent}/data/home/openclaw/.config/rclone/rclone.conf"
  local metadata_path="${ROOT_DIR}/agents/${agent}/workspace/.openclaw/google-drive-remotes.json"
  local marker_start
  local marker_end
  marker_start=$(printf "$MARKER_TEMPLATE_START" "$agent")
  marker_end=$(printf "$MARKER_TEMPLATE_END" "$agent")

  python3 - <<'PY' "$config_path" "$metadata_path" "$marker_start" "$marker_end" "$selected_json"
from pathlib import Path
import json
import sys

config_path = Path(sys.argv[1])
metadata_path = Path(sys.argv[2])
marker_start = sys.argv[3]
marker_end = sys.argv[4]
selected = json.loads(sys.argv[5])

def slugify(value: str) -> str:
    import re
    value = value.lower()
    value = re.sub(r'[^a-z0-9]+', '_', value)
    value = value.strip('_')
    return value or 'drive'

def display_name(value: str) -> str:
    return value.replace('/', '／').replace('"', "'")

used_remote_names = set()
lines = [marker_start, '[gdrive_my_drive]', 'type = alias', 'remote = gdrive:', '']
upstreams = []
metadata = []

for item in selected:
    name = item['name']
    if item.get('kind') == 'mydrive':
        mount_name = display_name(name)
        upstreams.append(f'"{mount_name}=gdrive_my_drive:"')
        metadata.append({'name': name, 'remote': 'gdrive_my_drive', 'path': 'gdrive_my_drive:', 'mount_name': mount_name})
        continue

    base = slugify(name)
    remote_name = f'gdrive_shared_{base}'
    suffix = 2
    while remote_name in used_remote_names:
        remote_name = f'gdrive_shared_{base}_{suffix}'
        suffix += 1
    used_remote_names.add(remote_name)
    mount_name = display_name(name)

    lines.extend([
        f'[{remote_name}]',
        'type = alias',
        f"remote = gdrive,team_drive={item['id']},root_folder_id=:",
        '',
    ])
    upstreams.append(f'"{mount_name}={remote_name}:"')
    metadata.append({'name': name, 'remote': remote_name, 'path': f'{remote_name}:', 'mount_name': mount_name})

if not upstreams:
    upstreams.append('"My Drive=gdrive_my_drive:"')

lines.extend([
    '[gdrive_all]',
    'type = combine',
    f"upstreams = {' '.join(upstreams)}",
    marker_end,
    '',
])

text = config_path.read_text(encoding='utf-8')
replacement = '\n'.join(lines)
if not replacement.endswith('\n'):
    replacement += '\n'

start_idx = text.find(marker_start)
end_idx = text.find(marker_end)
if start_idx != -1 and end_idx != -1 and end_idx >= start_idx:
    end_idx += len(marker_end)
    if end_idx < len(text) and text[end_idx] == '\n':
        end_idx += 1
    text = text[:start_idx] + replacement + text[end_idx:]
elif start_idx != -1:
    text = text[:start_idx] + replacement
else:
    if text and not text.endswith('\n'):
        text += '\n'
    text += replacement
config_path.write_text(text, encoding='utf-8')

metadata_path.parent.mkdir(parents=True, exist_ok=True)
metadata_path.write_text(json.dumps({
    'base_remote': 'gdrive',
    'combined_remote': 'gdrive_all',
    'selected': metadata,
}, indent=2, ensure_ascii=True) + '\n', encoding='utf-8')
PY
}

get_callback_url() {
  local agent="$1"
  local port_line
  port_line="$(docker compose port "$agent" 53683 | python3 - <<'PY'
import sys

line = sys.stdin.read().strip().splitlines()[0]
if line.startswith('['):
    port = line.rsplit(':', 1)[1]
else:
    port = line.split(':')[-1]
print(port)
PY
)"
  printf 'http://127.0.0.1:%s' "$port_line"
}

AGENTS=()
while IFS= read -r line; do
  [ -n "$line" ] && AGENTS+=("$line")
done < <(list_agents)
if [ ${#AGENTS[@]} -eq 0 ]; then
  printf 'No agents found under agents/.\n' >&2
  exit 1
fi

AVAILABLE_AGENTS_FILE="$(mktemp)"
printf '%s\n' "${AGENTS[@]}" >"$AVAILABLE_AGENTS_FILE"
SELECTED_AGENTS_FILE="$(mktemp)"
EMPTY_PRESET_FILE="$(mktemp)"
if [ -n "$PRESET_AGENTS" ]; then
  split_pipe_list "$PRESET_AGENTS" >"$SELECTED_AGENTS_FILE"
  validate_selection "$AVAILABLE_AGENTS_FILE" "$SELECTED_AGENTS_FILE"
else
  prompt_multi_select "Available agents:" "$SELECTED_AGENTS_FILE" "$EMPTY_PRESET_FILE" "${AGENTS[@]}"
fi
SELECTED_AGENTS=()
while IFS= read -r line; do
  [ -n "$line" ] && SELECTED_AGENTS+=("$line")
done <"$SELECTED_AGENTS_FILE"
rm -f "$SELECTED_AGENTS_FILE" "$AVAILABLE_AGENTS_FILE" "$EMPTY_PRESET_FILE"
printf '\nSelected agents: %s\n' "${SELECTED_AGENTS[*]}" >"$TTY_OUT"

for agent in "${SELECTED_AGENTS[@]}"; do
  ensure_base_config "$agent"
done

docker compose up -d "${SELECTED_AGENTS[@]}" >/dev/null

AUTH_AGENT="${SELECTED_AGENTS[0]}"
if docker compose exec -T "$AUTH_AGENT" bash -lc 'rclone backend drives gdrive: --json >/tmp/google-drive-drives.json' >/dev/null 2>&1; then
  printf 'Existing Google Drive token still works for %s; skipping reauthorization.\n' "$AUTH_AGENT" >"$TTY_OUT"
else
  CALLBACK_URL="$(get_callback_url "$AUTH_AGENT")"
  printf '\nStarting Google Drive authorization inside %s...\n' "$AUTH_AGENT" >"$TTY_OUT"
  printf 'Open the URL printed by rclone in your browser. Callback host URL: %s\n' "$CALLBACK_URL" >"$TTY_OUT"
  docker compose exec "$AUTH_AGENT" bash -lc 'rclone config update gdrive scope=drive config_is_local=true config_team_drive=false team_drive= root_folder_id= --all'
  docker compose exec -T "$AUTH_AGENT" bash -lc 'rclone backend drives gdrive: --json >/tmp/google-drive-drives.json'
fi

for agent in "${SELECTED_AGENTS[@]}"; do
  if [ "$agent" != "$AUTH_AGENT" ]; then
    copy_base_remote "$AUTH_AGENT" "$agent"
  fi
done

DRIVES_JSON="$(docker compose exec -T "$AUTH_AGENT" bash -lc 'cat /tmp/google-drive-drives.json')"
DRIVE_LINES_FILE="$(mktemp)"
DRIVE_OPTIONS_FILE="$(mktemp)"
SELECTED_DRIVES_FILE="$(mktemp)"

python3 - <<'PY' "$DRIVES_JSON" >"$DRIVE_LINES_FILE"
import json
import sys

drives = json.loads(sys.argv[1])
items = [{'id': '', 'name': 'My Drive', 'kind': 'mydrive'}]
items.extend(drives)
for item in items:
    print(json.dumps(item, ensure_ascii=True))
PY

python3 - <<'PY' "$DRIVE_LINES_FILE" >"$DRIVE_OPTIONS_FILE"
import json
import sys
from pathlib import Path

for line in Path(sys.argv[1]).read_text(encoding='utf-8').splitlines():
    line = line.strip()
    if not line:
        continue
    item = json.loads(line)
    name = item['name']
    if item.get('kind') == 'mydrive':
        name += ' (personal)'
    print(name)
PY

DRIVE_OPTIONS=()
while IFS= read -r line; do
  [ -n "$line" ] && DRIVE_OPTIONS+=("$line")
done <"$DRIVE_OPTIONS_FILE"

CURRENT_SELECTION_FILE="$(mktemp)"
current_selected_labels "$AUTH_AGENT" >"$CURRENT_SELECTION_FILE" || true
SELECTED_DRIVE_LABELS_FILE="$(mktemp)"
if [ -n "$PRESET_DRIVES" ]; then
  split_pipe_list "$PRESET_DRIVES" >"$SELECTED_DRIVE_LABELS_FILE"
  validate_selection "$DRIVE_OPTIONS_FILE" "$SELECTED_DRIVE_LABELS_FILE"
else
  prompt_multi_select "Available Google Drive roots:" "$SELECTED_DRIVE_LABELS_FILE" "$CURRENT_SELECTION_FILE" "${DRIVE_OPTIONS[@]}"
fi
SELECTED_DRIVE_LABELS=()
while IFS= read -r line; do
  [ -n "$line" ] && SELECTED_DRIVE_LABELS+=("$line")
done <"$SELECTED_DRIVE_LABELS_FILE"
rm -f "$SELECTED_DRIVE_LABELS_FILE" "$CURRENT_SELECTION_FILE"

python3 - <<'PY' "$DRIVE_LINES_FILE" "$SELECTED_DRIVES_FILE" "${SELECTED_DRIVE_LABELS[@]}"
import json
import sys
from pathlib import Path

drive_lines_path = Path(sys.argv[1])
selected_output_path = Path(sys.argv[2])
selected_labels = set(sys.argv[3:])
items = []
for line in drive_lines_path.read_text(encoding='utf-8').splitlines():
    line = line.strip()
    if not line:
        continue
    item = json.loads(line)
    label = item['name'] + (' (personal)' if item.get('kind') == 'mydrive' else '')
    if label in selected_labels:
        items.append(item)
selected_output_path.write_text(json.dumps(items, ensure_ascii=True), encoding='utf-8')
PY

SELECTED_DRIVES_JSON="$(cat "$SELECTED_DRIVES_FILE")"
rm -f "$DRIVE_LINES_FILE" "$DRIVE_OPTIONS_FILE" "$SELECTED_DRIVES_FILE"

for agent in "${SELECTED_AGENTS[@]}"; do
  write_remote_config "$agent" "$SELECTED_DRIVES_JSON"
done

docker compose restart "${SELECTED_AGENTS[@]}" >/dev/null

printf '\nDone. Updated agents: %s\n' "${SELECTED_AGENTS[*]}" >"$TTY_OUT"
for agent in "${SELECTED_AGENTS[@]}"; do
  printf '  - %s status: agents/%s/workspace/.openclaw/google-drive.json\n' "$agent" "$agent" >"$TTY_OUT"
done
