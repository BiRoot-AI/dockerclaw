#!/usr/bin/env python3
from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any, cast


ROOT = Path(__file__).resolve().parent.parent
MODULES_DIR = ROOT / "modules"


class GenerationError(Exception):
    pass


def ensure(condition: bool, message: str) -> None:
    if not condition:
        raise GenerationError(message)


def load_json(path: Path) -> dict[str, Any]:
    try:
        return cast(dict[str, Any], json.loads(path.read_text(encoding="utf-8")))
    except json.JSONDecodeError as exc:
        raise GenerationError(f"invalid JSON in {path}: {exc}") from exc


def resolve_lock_path(arg: str) -> Path:
    candidate = Path(arg)
    if candidate.is_absolute():
        return candidate
    if candidate.parts and candidate.parts[0] == "agents":
        return ROOT / candidate
    return ROOT / "agents" / arg / "modules.lock.json"


def unique(values: list[str]) -> list[str]:
    out: list[str] = []
    seen: set[str] = set()
    for value in values:
        if value not in seen:
            out.append(value)
            seen.add(value)
    return out


def module_runtime(module_name: str) -> dict[str, Any]:
    path = MODULES_DIR / module_name / "runtime.json"
    ensure(path.is_file(), f"missing runtime.json for module '{module_name}'")
    return load_json(path)


def generate_fragment(lock_path: Path) -> dict[str, Any]:
    ensure(lock_path.is_file(), f"lock file not found: {lock_path}")
    lock = load_json(lock_path)
    agent = lock.get("agent")
    ensure(bool(isinstance(agent, str) and agent), "lock missing agent name")
    modules_any = lock.get("modules")
    ensure(bool(isinstance(modules_any, list) and modules_any), "lock missing modules")
    modules = [str(x) for x in cast(list[Any], modules_any)]

    cap_add: list[str] = []
    devices: list[str] = []
    security_opt: list[str] = []
    environment: dict[str, str] = {}

    for module_name in modules:
        runtime = module_runtime(str(module_name))
        compose = runtime.get("compose", {})
        if not isinstance(compose, dict):
            continue

        for key in cast(list[Any], compose.get("cap_add", [])):
            if isinstance(key, str):
                cap_add.append(key)
        for key in cast(list[Any], compose.get("devices", [])):
            if isinstance(key, str):
                devices.append(key)
        for key in cast(list[Any], compose.get("security_opt", [])):
            if isinstance(key, str):
                security_opt.append(key)
        env = compose.get("environment", {})
        if isinstance(env, dict):
            for k, v in env.items():
                if isinstance(k, str) and isinstance(v, str):
                    existing = environment.get(k)
                    ensure(
                        existing in (None, v), f"compose environment conflict on '{k}'"
                    )
                    environment[k] = v

    return {
        "services": {
            agent: {
                "cap_add": unique(cap_add),
                "devices": unique(devices),
                "security_opt": unique(security_opt),
                "environment": environment,
            }
        }
    }


def main(argv: list[str]) -> int:
    if len(argv) < 2:
        print(
            "Usage: python3 scripts/generate-compose-fragment.py <agent-name|path-to-modules.lock.json> [output-path]",
            file=sys.stderr,
        )
        return 1

    lock_path = resolve_lock_path(argv[1])
    output_path = (
        Path(argv[2]) if len(argv) > 2 else ROOT / "build" / "compose.generated.json"
    )
    if not output_path.is_absolute():
        output_path = ROOT / output_path

    try:
        fragment = generate_fragment(lock_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(
            json.dumps(fragment, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
        )
    except GenerationError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    try:
        label = str(output_path.relative_to(ROOT))
    except ValueError:
        label = str(output_path)
    print(f"Wrote {label}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
