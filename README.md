# DockerClaw

<p align="center">
  The OS-level harness framework for OpenClaw.
</p>
<p align="center">
  面向 OpenClaw 的系统层级承载框架（OS harness）。
</p>

<p align="center">
  <a href="README.zh-CN.md">简体中文</a>
</p>

<p align="center">
  LGPL-3.0
</p>

<p align="center">
  Public alpha · framework-first · module ecosystem welcome
</p>

## Overview

DockerClaw exists because OpenClaw is excellent at agent runtime, but not opinionated enough about system composition.

OpenClaw gives you tools, sessions, prompts, skills, and browser control. What it does not give you is a rigorous way to compose the operating environment around those agents: packages, mounts, startup hooks, permissions, locales, platform compatibility, and per-agent system differences.

DockerClaw fills that gap.

It turns system capabilities into explicit modules, resolves them into validated locks, and uses those locks to drive build, compose, and runtime behavior.

## Why DockerClaw

Without a system layer, OpenClaw environments tend to drift.

- packages spread across ad hoc Dockerfiles
- runtime behavior leaks into startup scripts
- per-agent differences become hard to reason about
- platform assumptions stay implicit
- security boundaries become fragile

DockerClaw makes those concerns explicit.

- modules declare capability
- resources declare ownership
- locks declare resolved system shape
- validators protect structure and compatibility
- generators produce build and runtime artifacts

The result is a system that is safer, easier to reproduce, and much better suited for fast deployment.

## Project Status

DockerClaw is in a public alpha stage.

The architecture is already meaningful and usable. The ecosystem, target matrix, and generated runtime pipeline are still growing.

This is the right stage for contributors who want to help shape the system itself.

## Design Goals

- explicit system composition over implicit setup
- target-aware compatibility over undocumented assumptions
- generated artifacts over hand-expanded drift
- strong validation before runtime application
- modular growth without losing operational clarity

## Core Concepts

### OpenClaw vs DockerClaw

- OpenClaw handles agent runtime
- DockerClaw handles system composition

### Modules

Modules are platform-specific system implementation units.

Each module defines:

- identity and compatibility in `module.json`
- resource ownership in `resources.json`
- build/runtime behavior in `runtime.json`
- operating instructions in `instructions.md`

### Locks

Each agent resolves to a `modules.lock.json`.

That lock records:

- enabled modules
- target platform context
- resolved resource ownership
- merged runtime environment
- bootstrap order

### Targets

Modules are never assumed to be cross-platform by default.

Compatibility is explicit across:

- OS family
- base Dockerfile family
- distro or image family
- version ranges

## Current Modules

- `google-drive-mount`
- `xfce-desktop`
- `locale-pack`

## Build the Ecosystem

DockerClaw is not only a framework. It is an invitation.

If OpenClaw defines agent runtime, DockerClaw should define the system environment that makes those agents portable, safe, and composable.

We want developers to build open modules for:

- operating system integrations
- desktop and browser environments
- storage and mounts
- locale and platform packs
- validation, generation, and deployment workflows

If you want to contribute, start here:

- `CONTRIBUTING.md`
- `dev-rules/module-development.md`
- `modules/template-module/`

## Tooling

Validate module contracts:

```bash
python3 scripts/validate-modules.py
```

Generate an agent lock:

```bash
python3 scripts/generate-modules-lock.py <agent-name> <module> [<module> ...]
```

Validate an agent lock:

```bash
python3 scripts/validate-agent.py <agent-name|path-to-modules.lock.json>
```

Generate a Dockerfile from a lock:

```bash
python3 scripts/generate-dockerfile.py <agent-name|path-to-modules.lock.json> [output-path]
```

Generate a compose fragment from a lock:

```bash
python3 scripts/generate-compose-fragment.py <agent-name|path-to-modules.lock.json> [output-path]
```

Aggregate compose fragments:

```bash
python3 scripts/generate-compose.py <agent> [<agent> ...]
```

Prepare one agent end-to-end:

```bash
python3 scripts/prepare-agent.py <agent-name> <module> [<module> ...]
```

Prepare a stack from existing locks:

```bash
python3 scripts/prepare-stack.py <agent> [<agent> ...]
```

## Repository Structure

- `dockerclaw-framework.md` - framework and architecture model
- `dev-rules/` - implementation rules for humans and AI agents
- `modules/` - reusable DockerClaw modules
- `dockerfiles/` - Dockerfile families such as current and minimal bases
- `scripts/` - validators, generators, and orchestration helpers
- `agents/` - local machine state, intentionally gitignored

## Current Status

DockerClaw is an evolving framework, not a finished product.

What is already strong today:

- explicit module contract
- target-aware compatibility rules
- lock-driven composition
- generated Dockerfile and compose artifacts
- runtime module dispatch from validated locks

## Read Next

- Architecture: `dockerclaw-framework.md`
- Module development rules: `dev-rules/module-development.md`
- Lock example: `modules.lock.example.json`
- Contributing: `CONTRIBUTING.md`
- Security: `SECURITY.md`
- Roadmap: `roadmap/README.md`

## Philosophy

OpenClaw should remain great at runtime.

DockerClaw exists to make the system around that runtime safer, clearer, and easier to deploy.
