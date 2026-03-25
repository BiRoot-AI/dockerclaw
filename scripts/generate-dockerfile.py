#!/usr/bin/env python3
from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any, cast


ROOT = Path(__file__).resolve().parent.parent
MODULES_DIR = ROOT / "modules"
BASE_DOCKERFILE = ROOT / "dockerfiles" / "dockerfile-minimum"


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
    runtime_path = MODULES_DIR / module_name / "runtime.json"
    ensure(runtime_path.is_file(), f"missing runtime.json for module '{module_name}'")
    return load_json(runtime_path)


def render_apt_run(packages: list[str]) -> str:
    if not packages:
        return ""
    body = " \\\n    ".join(packages)
    return (
        "RUN apt-get update && apt-get install -y --no-install-recommends \\\n    "
        + body
        + " \\\n    && rm -rf /var/lib/apt/lists/*\n"
    )


def generate_from_lock(lock_path: Path) -> str:
    ensure(BASE_DOCKERFILE.is_file(), "missing dockerfiles/dockerfile-minimum")
    ensure(lock_path.is_file(), f"lock file not found: {lock_path}")

    lock = load_json(lock_path)
    modules_any = lock.get("modules")
    ensure(
        bool(isinstance(modules_any, list) and modules_any), "lock file has no modules"
    )
    modules = [str(x) for x in cast(list[Any], modules_any)]

    apt_packages: list[str] = []
    copy_steps: list[tuple[str, str]] = []

    for module_name in modules:
        runtime = module_runtime(module_name)
        build = runtime.get("build", {})
        if not isinstance(build, dict):
            continue

        apt = build.get("apt", [])
        if isinstance(apt, list):
            apt_packages.extend(str(x) for x in apt)

        copy_into_image = build.get("copy_into_image", [])
        if isinstance(copy_into_image, list):
            for item in copy_into_image:
                if not isinstance(item, dict):
                    continue
                src = item.get("from")
                dst = item.get("to")
                if isinstance(src, str) and isinstance(dst, str):
                    copy_steps.append((src, dst))

    apt_packages = unique(apt_packages)
    copy_step_keys = unique([f"{src}|{dst}" for src, dst in copy_steps])

    base = BASE_DOCKERFILE.read_text(encoding="utf-8").rstrip() + "\n\n"
    try:
        lock_label = str(lock_path.relative_to(ROOT))
    except ValueError:
        lock_label = str(lock_path)

    generated = [
        "# Generated from modules.lock.json",
        f"# Source lock: {lock_label}",
        "",
    ]

    if apt_packages:
        generated.append(render_apt_run(apt_packages).rstrip())
        generated.append("")

    for item in copy_step_keys:
        src, dst = item.split("|", 1)
        generated.append(f"COPY {src} {dst}")
    if copy_step_keys:
        generated.append("")

    generated.append("# End generated module additions")
    return base + "\n".join(generated).rstrip() + "\n"


def main(argv: list[str]) -> int:
    if len(argv) < 2:
        print(
            "Usage: python3 scripts/generate-dockerfile.py <agent-name|path-to-modules.lock.json> [output-path]",
            file=sys.stderr,
        )
        return 1

    lock_path = resolve_lock_path(argv[1])
    output_path = (
        Path(argv[2]) if len(argv) > 2 else ROOT / "build" / "Dockerfile.generated"
    )
    if not output_path.is_absolute():
        output_path = ROOT / output_path

    try:
        text = generate_from_lock(lock_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(text, encoding="utf-8")
    except GenerationError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    try:
        out_label = str(output_path.relative_to(ROOT))
    except ValueError:
        out_label = str(output_path)
    print(f"Wrote {out_label}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
