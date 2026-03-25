#!/usr/bin/env python3
from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any, cast


ROOT = Path(__file__).resolve().parent.parent
MODULES_DIR = ROOT / "modules"
REQUIRED_MODULE_FILES = ["module.json", "resources.json", "runtime.json"]


class ValidationError(Exception):
    pass


def ensure(condition: bool, message: str) -> None:
    if not condition:
        raise ValidationError(message)


def load_json(path: Path) -> dict:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ValidationError(
            f"invalid JSON in {path.relative_to(ROOT)}: {exc}"
        ) from exc


def as_dict(value: Any) -> dict[str, Any]:
    return cast(dict[str, Any], value)


def as_list(value: Any) -> list[Any]:
    return cast(list[Any], value)


def show_path(path: Path) -> str:
    try:
        return str(path.relative_to(ROOT))
    except ValueError:
        return str(path)


def _parse_version_parts(value: str) -> tuple[int, ...]:
    parts: list[int] = []
    for item in value.replace("-", ".").split("."):
        if item.isdigit():
            parts.append(int(item))
        else:
            break
    return tuple(parts) if parts else (0,)


def _version_matches(version: str, expr: str) -> bool:
    version_parts = _parse_version_parts(version)
    expr = expr.strip()
    if not expr:
        return False
    if expr.startswith(">="):
        return version_parts >= _parse_version_parts(expr[2:])
    if expr.startswith("<="):
        return version_parts <= _parse_version_parts(expr[2:])
    if expr.startswith(">"):
        return version_parts > _parse_version_parts(expr[1:])
    if expr.startswith("<"):
        return version_parts < _parse_version_parts(expr[1:])
    if expr.startswith("=="):
        return version_parts == _parse_version_parts(expr[2:])
    return version == expr or version_parts == _parse_version_parts(expr)


def load_module_bundle(name: str) -> tuple[dict, dict, dict]:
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
    candidate = Path(arg)
    if candidate.is_absolute():
        return candidate
    if candidate.parts and candidate.parts[0] == "agents":
        return ROOT / candidate
    return ROOT / "agents" / arg / "modules.lock.json"


def validate_lock(lock_path: Path) -> None:
    ensure(lock_path.is_file(), f"lock file not found: {show_path(lock_path)}")
    lock = load_json(lock_path)

    agent = lock.get("agent")
    ensure(
        bool(isinstance(agent, str) and agent),
        f"invalid agent name in {show_path(lock_path)}",
    )
    ensure(
        isinstance(lock.get("version"), int),
        f"invalid version in {show_path(lock_path)}",
    )

    target_any: Any = lock.get("target")
    ensure(
        isinstance(target_any, dict),
        f"target section missing in {show_path(lock_path)}",
    )
    target = as_dict(target_any)
    for key in ["os_family", "base_family", "distro", "version"]:
        value = target.get(key)
        ensure(
            bool(isinstance(value, str) and value),
            f"target.{key} must be a non-empty string in {show_path(lock_path)}",
        )

    modules_any: Any = lock.get("modules")
    ensure(
        bool(isinstance(modules_any, list) and modules_any),
        f"modules list missing or empty in {show_path(lock_path)}",
    )
    modules = as_list(modules_any)
    ensure(
        all(isinstance(item, str) and item for item in modules),
        f"modules list contains invalid entries in {show_path(lock_path)}",
    )
    modules = [str(item) for item in modules]

    inputs_any: Any = lock.get("inputs", {})
    ensure(
        isinstance(inputs_any, dict),
        f"inputs section must be an object in {show_path(lock_path)}",
    )
    lock_inputs = as_dict(inputs_any)

    runtime_any: Any = lock.get("runtime")
    ensure(
        isinstance(runtime_any, dict),
        f"runtime section missing in {show_path(lock_path)}",
    )
    runtime = as_dict(runtime_any)
    bootstrap_any: Any = runtime.get("bootstrap_order")
    ensure(
        isinstance(bootstrap_any, list),
        f"runtime.bootstrap_order missing in {show_path(lock_path)}",
    )
    bootstrap_order = [str(item) for item in as_list(bootstrap_any)]

    resources_any: Any = lock.get("resources")
    ensure(
        isinstance(resources_any, dict),
        f"resources section missing in {show_path(lock_path)}",
    )
    resources = as_dict(resources_any)
    for key in ["filesystem", "env", "ports"]:
        ensure(
            isinstance(resources.get(key), dict),
            f"resources.{key} missing in {show_path(lock_path)}",
        )

    module_resources: dict[str, dict] = {}
    module_runtimes: dict[str, dict] = {}
    for module_name in modules:
        module_meta, res, run = load_module_bundle(module_name)
        ensure(
            module_meta.get("name") == module_name,
            f"module name mismatch for '{module_name}'",
        )

        compatibility = module_meta.get("compatibility", {})
        ensure(
            isinstance(compatibility, dict),
            f"module '{module_name}' missing compatibility object",
        )
        compatibility = as_dict(compatibility)
        os_families = compatibility.get("os_families", [])
        base_families = compatibility.get("base_families", [])
        distros = compatibility.get("distros", [])
        version_ranges = compatibility.get("version_ranges", [])
        ensure(
            isinstance(os_families, list),
            f"module '{module_name}' compatibility.os_families must be a list",
        )
        ensure(
            isinstance(base_families, list),
            f"module '{module_name}' compatibility.base_families must be a list",
        )
        ensure(
            isinstance(distros, list),
            f"module '{module_name}' compatibility.distros must be a list",
        )
        ensure(
            isinstance(version_ranges, list),
            f"module '{module_name}' compatibility.version_ranges must be a list",
        )
        ensure(
            target["os_family"] in os_families,
            f"module '{module_name}' is not compatible with os_family '{target['os_family']}' in {show_path(lock_path)}",
        )
        ensure(
            target["base_family"] in base_families,
            f"module '{module_name}' is not compatible with base_family '{target['base_family']}' in {show_path(lock_path)}",
        )
        ensure(
            target["distro"] in distros,
            f"module '{module_name}' is not compatible with distro '{target['distro']}' in {show_path(lock_path)}",
        )
        ensure(
            any(
                _version_matches(target["version"], str(expr))
                for expr in version_ranges
            ),
            f"module '{module_name}' is not compatible with version '{target['version']}' in {show_path(lock_path)}",
        )

        deps = module_meta.get("dependencies", {})
        if isinstance(deps, dict):
            for dep in deps.get("required", []):
                ensure(
                    dep in modules,
                    f"module '{module_name}' requires missing module '{dep}' in {show_path(lock_path)}",
                )

        incompatible = module_meta.get("incompatible_with", [])
        if isinstance(incompatible, list):
            for dep in incompatible:
                ensure(
                    dep not in modules,
                    f"module '{module_name}' is incompatible with '{dep}' in {show_path(lock_path)}",
                )

        module_resources[module_name] = res
        module_runtimes[module_name] = run

    ensure(
        len(set(modules)) == len(modules),
        f"duplicate module names in {show_path(lock_path)}",
    )
    ensure(
        set(bootstrap_order) == set(modules),
        f"bootstrap_order must contain exactly the same module names as modules in {show_path(lock_path)}",
    )

    expected_fs: dict[str, str] = {}
    expected_env: dict[str, str] = {}
    expected_ports: dict[str, str] = {}
    expected_bootstrap: list[str] = []

    for module_name in modules:
        res = module_resources[module_name]
        run = module_runtimes[module_name]

        filesystem: Any = res.get("filesystem", {})
        if not isinstance(filesystem, dict):
            filesystem = {}
        filesystem_dict = as_dict(filesystem)
        for item in as_list(filesystem_dict.get("exclusive", [])):
            path = item.get("path")
            if isinstance(path, str) and path:
                expected_fs[path] = module_name

        env: Any = res.get("env", {})
        if not isinstance(env, dict):
            env = {}
        env_dict = as_dict(env)
        for item in as_list(env_dict.get("owned", [])):
            if isinstance(item, str) and item:
                expected_env[item] = module_name

        ports: Any = res.get("ports", {})
        if not isinstance(ports, dict):
            ports = {}
        ports_dict = as_dict(ports)
        for item in as_list(ports_dict.get("reserved", [])):
            port = item.get("container")
            if isinstance(port, int):
                expected_ports[f"{port}/container"] = module_name

        bootstrap: Any = run.get("bootstrap", {})
        if not isinstance(bootstrap, dict):
            bootstrap = {}
        bootstrap_dict = as_dict(bootstrap)
        hook_name = bootstrap_dict.get("hook_name")
        if isinstance(hook_name, str) and hook_name:
            expected_bootstrap.append(hook_name)
        else:
            expected_bootstrap.append(module_name)

        inputs = run.get("inputs", {})
        if isinstance(inputs, dict):
            required_inputs = inputs.get("required", {})
            if isinstance(required_inputs, dict):
                module_input_values = lock_inputs.get(module_name, {})
                if not isinstance(module_input_values, dict):
                    module_input_values = {}
                for input_name in required_inputs.keys():
                    ensure(
                        input_name in module_input_values,
                        f"module '{module_name}' requires input '{input_name}' in {show_path(lock_path)}",
                    )

    ensure(
        resources.get("filesystem") == expected_fs,
        f"resources.filesystem does not match declared module ownership in {show_path(lock_path)}",
    )
    ensure(
        resources.get("env") == expected_env,
        f"resources.env does not match declared module ownership in {show_path(lock_path)}",
    )
    ensure(
        resources.get("ports") == expected_ports,
        f"resources.ports does not match declared module ownership in {show_path(lock_path)}",
    )
    ensure(
        bootstrap_order == expected_bootstrap,
        f"runtime.bootstrap_order does not match module bootstrap declarations in {show_path(lock_path)}",
    )


def main(argv: list[str]) -> int:
    if len(argv) < 2:
        print(
            "Usage: python3 scripts/validate-agent.py <agent-name|agents/<name>/modules.lock.json>",
            file=sys.stderr,
        )
        return 1

    try:
        lock_path = resolve_lock_path(argv[1])
        validate_lock(lock_path)
    except ValidationError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    print(f"Validated agent lock successfully: {show_path(lock_path)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
