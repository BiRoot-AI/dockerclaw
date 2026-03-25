#!/usr/bin/env python3
from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import cast


ROOT = Path(__file__).resolve().parent.parent
MODULES_DIR = ROOT / "modules"
REQUIRED_FILES = ["module.json", "resources.json", "runtime.json"]
ALLOWED_SHARED_STATES = {
    "disabled",
    "configured",
    "waiting_prereq",
    "active",
    "degraded",
    "failed",
}


class ValidationError(Exception):
    pass


def load_json(path: Path) -> dict:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ValidationError(
            f"invalid JSON in {path.relative_to(ROOT)}: {exc}"
        ) from exc


def ensure(condition: bool, message: str) -> None:
    if not condition:
        raise ValidationError(message)


def validate_module_dir(module_dir: Path) -> tuple[dict, dict, dict]:
    for name in REQUIRED_FILES:
        ensure(
            (module_dir / name).is_file(),
            f"missing {name} in {module_dir.relative_to(ROOT)}",
        )

    module = load_json(module_dir / "module.json")
    resources = load_json(module_dir / "resources.json")
    runtime = load_json(module_dir / "runtime.json")

    ensure(
        module.get("name") == module_dir.name,
        f"module name mismatch in {module_dir.relative_to(ROOT)}/module.json",
    )
    ensure(
        module.get("kind") == "module",
        f"module kind must be 'module' in {module_dir.relative_to(ROOT)}/module.json",
    )
    ensure(
        isinstance(module.get("version"), int),
        f"module version must be integer in {module_dir.relative_to(ROOT)}/module.json",
    )

    deps = module.get("dependencies", {})
    ensure(
        isinstance(deps, dict),
        f"dependencies must be an object in {module_dir.relative_to(ROOT)}/module.json",
    )
    for dep_key in ["required", "optional"]:
        value = deps.get(dep_key)
        ensure(
            isinstance(value, list),
            f"dependencies.{dep_key} must be a list in {module_dir.relative_to(ROOT)}/module.json",
        )

    incompatible = module.get("incompatible_with", [])
    ensure(
        isinstance(incompatible, list),
        f"incompatible_with must be a list in {module_dir.relative_to(ROOT)}/module.json",
    )

    compatibility = module.get("compatibility")
    ensure(
        isinstance(compatibility, dict),
        f"compatibility must be an object in {module_dir.relative_to(ROOT)}/module.json",
    )
    compatibility = cast(dict[str, list[str]], compatibility)
    for key in ["os_families", "base_families", "distros", "version_ranges"]:
        value = compatibility.get(key)
        ensure(
            bool(isinstance(value, list) and value),
            f"compatibility.{key} must be a non-empty list in {module_dir.relative_to(ROOT)}/module.json",
        )
        value = cast(list[str], value)
        ensure(
            all(isinstance(item, str) and item for item in value),
            f"compatibility.{key} must contain non-empty strings in {module_dir.relative_to(ROOT)}/module.json",
        )

    for top in ["filesystem", "env", "ports", "devices", "capabilities"]:
        ensure(
            top in resources,
            f"resources.json missing top-level key '{top}' in {module_dir.relative_to(ROOT)}",
        )

    bootstrap = runtime.get("bootstrap", {})
    script_name = bootstrap.get("script")
    if script_name:
        ensure(
            (module_dir / script_name).is_file(),
            f"bootstrap script '{script_name}' missing in {module_dir.relative_to(ROOT)}",
        )

    status = runtime.get("status", {})
    states = status.get("states", [])
    state_map = status.get("shared_state_map", {})
    for state_name, shared in state_map.items():
        ensure(
            state_name in states,
            f"shared_state_map references unknown state '{state_name}' in {module_dir.relative_to(ROOT)}/runtime.json",
        )
        ensure(
            shared in ALLOWED_SHARED_STATES,
            f"invalid shared state '{shared}' in {module_dir.relative_to(ROOT)}/runtime.json",
        )

    inputs = runtime.get("inputs", {})
    for bucket in ["required", "optional"]:
        ensure(
            bucket in inputs,
            f"runtime.json missing inputs.{bucket} in {module_dir.relative_to(ROOT)}",
        )
        ensure(
            isinstance(inputs.get(bucket), dict),
            f"runtime.json inputs.{bucket} must be an object in {module_dir.relative_to(ROOT)}",
        )

    for input_name, spec in inputs.get("required", {}).items():
        ensure(
            isinstance(spec, dict),
            f"required input '{input_name}' must be an object in {module_dir.relative_to(ROOT)}/runtime.json",
        )
        ensure(
            "type" in spec,
            f"required input '{input_name}' missing type in {module_dir.relative_to(ROOT)}/runtime.json",
        )

    for input_name, spec in inputs.get("optional", {}).items():
        ensure(
            isinstance(spec, dict),
            f"optional input '{input_name}' must be an object in {module_dir.relative_to(ROOT)}/runtime.json",
        )
        ensure(
            "type" in spec and "default" in spec,
            f"optional input '{input_name}' must define type and default in {module_dir.relative_to(ROOT)}/runtime.json",
        )

    return module, resources, runtime


def main() -> int:
    if not MODULES_DIR.is_dir():
        print("No modules directory found.", file=sys.stderr)
        return 1

    errors: list[str] = []
    fs_exclusive: dict[str, str] = {}
    env_owned: dict[str, str] = {}
    ports_reserved: dict[str, str] = {}
    module_names: set[str] = set()
    module_deps: dict[str, tuple[list[str], list[str]]] = {}

    module_dirs = sorted([p for p in MODULES_DIR.iterdir() if p.is_dir()])
    for module_dir in module_dirs:
        try:
            module, resources, _runtime = validate_module_dir(module_dir)
            name = module["name"]
            module_names.add(name)
            deps = cast(dict[str, list[str]], module.get("dependencies", {}))
            incompatible = cast(list[str], module.get("incompatible_with", []))
            module_deps[name] = (deps.get("required", []), incompatible)

            for item in resources.get("filesystem", {}).get("exclusive", []):
                path = item.get("path")
                ensure(
                    bool(isinstance(path, str) and path),
                    f"filesystem.exclusive path missing in {module_dir.relative_to(ROOT)}/resources.json",
                )
                owner = fs_exclusive.setdefault(path, name)
                ensure(
                    owner == name,
                    f"filesystem exclusive conflict on '{path}' between '{owner}' and '{name}'",
                )

            for key in resources.get("env", {}).get("owned", []):
                ensure(
                    bool(isinstance(key, str) and key),
                    f"env.owned value invalid in {module_dir.relative_to(ROOT)}/resources.json",
                )
                owner = env_owned.setdefault(key, name)
                ensure(
                    owner == name,
                    f"env ownership conflict on '{key}' between '{owner}' and '{name}'",
                )

            for item in resources.get("ports", {}).get("reserved", []):
                container = item.get("container")
                ensure(
                    isinstance(container, int),
                    f"reserved container port invalid in {module_dir.relative_to(ROOT)}/resources.json",
                )
                port_key = f"{container}/container"
                owner = ports_reserved.setdefault(port_key, name)
                ensure(
                    owner == name,
                    f"port conflict on '{port_key}' between '{owner}' and '{name}'",
                )
        except ValidationError as exc:
            errors.append(str(exc))

    for module_name, (required, incompatible) in module_deps.items():
        for dep in required:
            if dep not in module_names:
                errors.append(f"module '{module_name}' requires missing module '{dep}'")
        for dep in incompatible:
            if dep in module_names:
                errors.append(f"module '{module_name}' is incompatible with '{dep}'")

    if errors:
        for err in errors:
            print(f"ERROR: {err}", file=sys.stderr)
        return 1

    print(f"Validated {len(module_dirs)} modules successfully.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
