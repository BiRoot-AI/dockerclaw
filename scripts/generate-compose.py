#!/usr/bin/env python3
from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any, cast


ROOT = Path(__file__).resolve().parent.parent
BUILD_DIR = ROOT / "build"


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


def fragment_path(agent: str) -> Path:
    return BUILD_DIR / f"{agent}.compose.generated.json"


def yaml_quote(value: str) -> str:
    return '"' + value.replace('"', '\\"') + '"'


def render_service(name: str, payload: dict[str, Any]) -> list[str]:
    lines = [f"  {name}:"]

    for key in ["cap_add", "devices", "security_opt"]:
        values = payload.get(key, [])
        if isinstance(values, list) and values:
            lines.append(f"    {key}:")
            for item in values:
                lines.append(f"      - {item}")

    env = payload.get("environment", {})
    if isinstance(env, dict) and env:
        lines.append("    environment:")
        for key in sorted(env.keys()):
            value = env[key]
            if isinstance(value, str):
                lines.append(f"      {key}: {yaml_quote(value)}")

    if len(lines) == 1:
        lines.append("    {}")
    return lines


def generate(agents: list[str]) -> str:
    ensure(bool(agents), "at least one agent is required")
    services: dict[str, dict[str, Any]] = {}

    for agent in agents:
        path = fragment_path(agent)
        ensure(
            path.is_file(),
            f"missing fragment for agent '{agent}': {path.relative_to(ROOT)}",
        )
        payload = load_json(path)
        svc = payload.get("services", {})
        ensure(
            isinstance(svc, dict) and agent in svc,
            f"fragment for '{agent}' missing matching service block",
        )
        service_payload = svc[agent]
        ensure(
            isinstance(service_payload, dict),
            f"service block for '{agent}' must be an object",
        )
        services[agent] = cast(dict[str, Any], service_payload)

    lines = ["services:"]
    for agent in agents:
        lines.extend(render_service(agent, services[agent]))
    lines.append("")
    return "\n".join(lines)


def main(argv: list[str]) -> int:
    if len(argv) < 2:
        print(
            "Usage: python3 scripts/generate-compose.py <agent> [<agent> ...]",
            file=sys.stderr,
        )
        return 1

    agents = argv[1:]
    out_path = BUILD_DIR / "docker-compose.generated.yml"

    try:
        text = generate(agents)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(text, encoding="utf-8")
    except GenerationError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    print(f"Wrote {out_path.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
