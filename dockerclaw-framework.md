# DockerClaw Framework

## Definition

`dockerclaw` is the system layer above `OpenClaw`.

- `OpenClaw` owns agent runtime, tools, sessions, prompts, browser control, and skills.
- `dockerclaw` owns container architecture, OS packages, mounts, startup behavior, and per-agent system composition.

Short rule:

- `skills` change agent behavior inside OpenClaw
- `modules` change the system environment around OpenClaw

## Layers

1. `OpenClaw`
   - prompts, tools, skills, sessions, browser runtime
2. `DockerClaw modules`
   - packages, devices, mounts, startup hooks, helper scripts, status files
3. `Agents`
   - local instances that select modules and keep private state
4. `module_profiles` (reserved)
   - future reusable module bundles between modules and agents

## State Boundary

- `agents/` is local machine state and should be gitignored by default
- local task notes, local logs, and unfinished private integrations should stay outside the public framework surface
- framework docs describe patterns, not private agent contents
- runtime mountpoints must not live directly inside `workspace`
- `workspace` may contain helper links, but not the real mount

## Module Contract

Each module follows one compact contract:

```text
modules/
  <module-name>/
    module.json
    resources.json
    runtime.json
    instructions.md
    bootstrap.sh
    README.md
```

Purpose of each file:

- `module.json` - identity, ownership, dependencies, compatibility
- `resources.json` - resource ownership and conflict declaration
- `runtime.json` - build/runtime/bootstrap/input/status behavior
- `instructions.md` - human- and agent-readable operating guide
- `bootstrap.sh` - optional runtime hook implementation
- `README.md` - concise module overview

Compatibility rule for `module.json`:

- every module must declare an explicit `compatibility` object
- `compatibility` must describe:
  - `os_families`
  - `base_families`
  - `distros`
  - `version_ranges`
- modules may support multiple OS families, multiple distro/image families, and multiple version ranges
- compatibility must be explicit even when only one current platform is supported
- agent validation must check module compatibility against the lock target, not only against JSON shape

## Core Rules

- `module.json` is descriptive
- `resources.json` is the conflict source of truth
- `runtime.json` is the integration source of truth
- every module is platform-specific; no module should be assumed cross-OS by default
- module compatibility must be explicit about OS family, distro/image family, and version intent
- modules must declare exclusive paths, owned env vars, and reserved ports explicitly
- modules must keep runtime logic idempotent
- modules must degrade safely when prerequisites are missing
- modules must not silently switch to materially different behavior

## Shared Module States

Operational modules should map their local states onto this shared lifecycle:

- `disabled`
- `configured`
- `waiting_prereq`
- `active`
- `degraded`
- `failed`

Module-specific states may exist, but they should map to one of these shared states.

## Module Inputs

Module inputs live inside `runtime.json`.

Rules:

- required inputs must resolve before composition completes
- optional inputs must have defaults
- inputs should map to runtime behavior, env vars, paths, or generated settings
- input names should stay stable even if internal wiring changes

## Platform Context

Modules are system cookbooks, not abstract feature flags.

Every module should be understood in a concrete platform context:

- OS family
- distro or image family
- version line
- package manager behavior
- filesystem and service model

Implications:

- the same logical module may need different implementations on different platforms
- `module.json` should declare compatibility, not imply universality
- `runtime.json` should describe the concrete implementation for the supported platform target
- `instructions.md` should call out platform assumptions and version-sensitive steps

Example:

- `locale-pack` is primarily a system locale module
- it may require locale packages, locale generation, fonts, and environment export at the OS level
- runtime env is only one part of the behavior

## Composition Lock

Modules describe intent. Agents run resolved compositions.

Resolved composition lives in:

```text
agents/<name>/modules.lock.json
```

`modules.lock.json` is:

- an agent artifact, not a module file
- the resolved output of composition
- the source runtime should consume after validation

It records:

- enabled modules
- target platform context
- resolved resource ownership
- merged runtime environment
- bootstrap execution order

Related commands:

- generate: `python3 scripts/generate-modules-lock.py <agent-name> <module> [<module> ...]`
- validate modules: `python3 scripts/validate-modules.py`
- validate agent lock: `python3 scripts/validate-agent.py <agent-name|path-to-modules.lock.json>`
- generate Dockerfile: `python3 scripts/generate-dockerfile.py <agent-name|path-to-modules.lock.json> [output-path]`
- generate compose fragment: `python3 scripts/generate-compose-fragment.py <agent-name|path-to-modules.lock.json> [output-path]`
- aggregate compose fragments: `python3 scripts/generate-compose.py <agent> [<agent> ...]`
- prepare one agent end-to-end: `python3 scripts/prepare-agent.py <agent-name> <module> [<module> ...]`
- prepare a current stack from existing locks: `python3 scripts/prepare-stack.py <agent> [<agent> ...]`

Composition rule:

- any module add, remove, or change triggers full agent recomposition
- the whole module set must be re-checked, not just the changed module
- only a fully validated recomposition may produce a new `modules.lock.json`
- runtime should consume the latest validated lock, never partial edits

## Runtime Model

- `bootstrap-agent.sh` remains the top-level startup entrypoint
- top-level bootstrap should increasingly act as a dispatcher, not a logic bucket
- module runtime behavior should move into module bootstrap hooks
- runtime should be driven by `modules.lock.json`

## Build Model

- `dockerfiles/dockerfile-minimum` should stay minimal and hold only universal runtime requirements
- `dockerfiles/dockerfile-current` is the compatibility runtime Dockerfile used by current compose flows
- module-specific packages and image additions should come from module `runtime.json`
- generated Dockerfiles should be derived from `modules.lock.json`, not hand-expanded per agent

Current generator:

- `python3 scripts/generate-dockerfile.py <agent-name|path-to-modules.lock.json> [output-path]`
- `python3 scripts/generate-compose-fragment.py <agent-name|path-to-modules.lock.json> [output-path]`

## Current Reference Module

The first real DockerClaw module is:

- `modules/google-drive-mount/`

The second real DockerClaw module is:

- `modules/xfce-desktop/`

The third real DockerClaw module is:

- `modules/locale-pack/`

It establishes the current reference pattern for:

- JSON module metadata
- instructions for humans and AI agents
- runtime bootstrap hook delegation
- lock-driven composition

## Development Rules

Framework architecture lives here.

Execution and implementation rules live under:

- `dev-rules/`

Current example:

- `dev-rules/module-development.md`

## One-Sentence Summary

`dockerclaw` is a modular system architecture above OpenClaw that composes per-agent container runtime behavior from reusable infrastructure modules and resolves that composition into a validated `modules.lock.json`.
