#!/usr/bin/env python3
from __future__ import annotations

import subprocess
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent


def run(cmd: list[str]) -> None:
    subprocess.run(cmd, cwd=ROOT, check=True)


def main(argv: list[str]) -> int:
    if len(argv) < 2:
        print(
            "Usage: python3 scripts/prepare-stack.py <agent> [<agent> ...]",
            file=sys.stderr,
        )
        return 1

    agents = argv[1:]
    run([sys.executable, "scripts/validate-modules.py"])
    for agent in agents:
        run([sys.executable, "scripts/validate-agent.py", agent])
        run(
            [
                sys.executable,
                "scripts/generate-dockerfile.py",
                agent,
                f"build/{agent}.Dockerfile",
            ]
        )
        run(
            [
                sys.executable,
                "scripts/generate-compose-fragment.py",
                agent,
                f"build/{agent}.compose.generated.json",
            ]
        )
    run([sys.executable, "scripts/generate-compose.py", *agents])
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
