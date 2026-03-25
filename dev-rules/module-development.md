# Module Development Rules

Audience:

- AI coding agents
- human maintainers

Use this document when creating or modifying DockerClaw modules.

Core rule:

- a module is a system-level capability unit above OpenClaw skills

Required module files:

- `module.json`
- `resources.json`
- `runtime.json`
- `instructions.md`

Recommended implementation files:

- `bootstrap.sh`
- `README.md`

Development rules:

- keep module identity in `module.json`
- keep resource ownership and conflict declarations in `resources.json`
- keep build/runtime/bootstrap/input/status behavior in `runtime.json`
- keep human/AI operating steps in `instructions.md`
- keep bootstrap logic idempotent
- keep runtime mounts out of `workspace`
- declare exclusive paths, owned env vars, and reserved ports explicitly
- prefer stable defaults and explicit inputs over hidden assumptions
- any module change requires full agent recomposition before a new `modules.lock.json` is accepted
- treat every module as platform-specific by default
- record OS family, distro/image family, and version assumptions in `module.json` compatibility and `instructions.md`
- allow explicit compatibility with multiple OS families, multiple base Dockerfile families, and multiple version ranges when the implementation truly supports them
- if a module changes system locale, fonts, packages, or services, separate image-build behavior from runtime env behavior explicitly

Validation rules:

- run `python3 scripts/validate-modules.py`
- regenerate affected agent locks when module behavior changes
- run `python3 scripts/validate-agent.py <agent-name|path-to-modules.lock.json>` after recomposition

Current reference module:

- `modules/google-drive-mount/`
