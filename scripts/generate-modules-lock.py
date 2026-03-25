#!/usr/bin/env python3
from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, cast


ROOT = Path(__file__).resolve().parent.parent
MODULES_DIR = ROOT / "modules"
REQUIRED_MODULE_FILES = ["module.json", "resources.json", "runtime.json"]


class GenerationError(Exception):
    pass


def ensure(condition: bool, message: str) -> None:
    if not condition:
        raise GenerationError(message)


def load_json(path: Path) -> dict[str, Any]:
    try:
        return cast(dict[str, Any], json.loads(path.read_text(encoding="utf-8")))
    except json.JSONDecodeError as exc:
        raise GenerationError(
            f"invalid JSON in {path.relative_to(ROOT)}: {exc}"
        ) from exc


def load_module_bundle(
    name: str,
) -> tuple[dict[str, Any], dict[str, Any], dict[str, Any]]:
    module_dir = MODULES_DIR / name
    ensure(module_dir.is_dir(), f"referenced module '{name}' does not exist")
    for filename in REQUIRED_MODULE_FILES:
        ensure((module_dir / filename).is_file(), f"module '{name}' missing {filename}")
    return (
        load_json(module_dir / "module.json"),
        load_json(module_dir / "resources.json"),
        load_json(module_dir / "runtime.json"),
    )


def resolve_lock_path(arg: str) -> Path:
    return ROOT / "agents" / arg / "modules.lock.json"


def resolve_config_lock_path(arg: str) -> Path:
    return ROOT / "agents" / arg / "config" / "modules.lock.json"


def unique(values: list[str]) -> list[str]:
    out: list[str] = []
    seen: set[str] = set()
    for value in values:
        if value not in seen:
            out.append(value)
            seen.add(value)
    return out


def generate(agent: str, modules: list[str]) -> dict[str, Any]:
    ensure(bool(modules), "at least one module is required")
    modules = unique(modules)

    fs: dict[str, str] = {}
    env: dict[str, str] = {}
    ports: dict[str, str] = {}
    environment: dict[str, str] = {}
    bootstrap_order: list[str] = []

    for module_name in modules:
        meta, resources, runtime = load_module_bundle(module_name)
        ensure(
            meta.get("name") == module_name, f"module name mismatch for '{module_name}'"
        )

        filesystem = resources.get("filesystem", {})
        if isinstance(filesystem, dict):
            for item in cast(list[Any], filesystem.get("exclusive", [])):
                path = item.get("path") if isinstance(item, dict) else None
                if isinstance(path, str) and path:
                    ensure(path not in fs, f"filesystem exclusive conflict on '{path}'")
                    fs[path] = module_name

        env_owned = resources.get("env", {})
        if isinstance(env_owned, dict):
            for key in cast(list[Any], env_owned.get("owned", [])):
                if isinstance(key, str) and key:
                    ensure(key not in env, f"env ownership conflict on '{key}'")
                    env[key] = module_name

        ports_reserved = resources.get("ports", {})
        if isinstance(ports_reserved, dict):
            for item in cast(list[Any], ports_reserved.get("reserved", [])):
                port = item.get("container") if isinstance(item, dict) else None
                if isinstance(port, int):
                    port_key = f"{port}/container"
                    ensure(port_key not in ports, f"port conflict on '{port_key}'")
                    ports[port_key] = module_name

        compose = runtime.get("compose", {})
        if isinstance(compose, dict):
            env_block = compose.get("environment", {})
            if isinstance(env_block, dict):
                for key, value in env_block.items():
                    if isinstance(key, str) and isinstance(value, str):
                        existing = environment.get(key)
                        ensure(
                            existing in (None, value),
                            f"environment value conflict on '{key}'",
                        )
                        environment[key] = value

        bootstrap = runtime.get("bootstrap", {})
        hook_name = None
        if isinstance(bootstrap, dict):
            hook_name = bootstrap.get("hook_name")
        bootstrap_order.append(
            hook_name if isinstance(hook_name, str) and hook_name else module_name
        )

    inputs: dict[str, Any] = {}
    for module_name in modules:
        runtime = load_module_bundle(module_name)[2]
        input_block = runtime.get("inputs", {})
        if not isinstance(input_block, dict):
            continue
        optional = input_block.get("optional", {})
        if not isinstance(optional, dict):
            continue
        module_inputs: dict[str, Any] = {}
        for input_name, spec in optional.items():
            if isinstance(spec, dict) and "default" in spec:
                module_inputs[input_name] = spec["default"]
        if module_inputs:
            inputs[module_name] = module_inputs

    return {
        "agent": agent,
        "version": 1,
        "target": {
            "os_family": "linux",
            "base_family": "dockerfile-current",
            "distro": "debian-bookworm",
            "version": "12",
        },
        "modules": modules,
        "inputs": inputs,
        "resources": {
            "filesystem": fs,
            "env": env,
            "ports": ports,
        },
        "runtime": {
            "environment": environment,
            "bootstrap_order": bootstrap_order,
        },
        "generated_at": datetime.now(timezone.utc)
        .replace(microsecond=0)
        .isoformat()
        .replace("+00:00", "Z"),
    }


def main(argv: list[str]) -> int:
    if len(argv) < 3:
        print(
            "Usage: python3 scripts/generate-modules-lock.py <agent-name> <module> [<module> ...]",
            file=sys.stderr,
        )
        return 1

    agent = argv[1]
    modules = argv[2:]

    try:
        payload = generate(agent, modules)
        lock_path = resolve_lock_path(agent)
        config_lock_path = resolve_config_lock_path(agent)
        lock_path.parent.mkdir(parents=True, exist_ok=True)
        config_lock_path.parent.mkdir(parents=True, exist_ok=True)
        text = json.dumps(payload, indent=2, ensure_ascii=False) + "\n"
        lock_path.write_text(text, encoding="utf-8")
        config_lock_path.write_text(text, encoding="utf-8")
    except GenerationError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    print(f"Wrote {lock_path.relative_to(ROOT)}")
    print(f"Wrote {config_lock_path.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
