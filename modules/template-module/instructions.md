# template-module instructions

## Purpose

This is the reference operating template for future DockerClaw modules.

## Prerequisites

- The module directory exists under `modules/template-module/`
- Its three JSON contract files are present and valid

## Install

- Add or adapt `bootstrap.sh` if the module needs runtime behavior
- Add build/runtime data to `runtime.json`
- Add resource ownership data to `resources.json`

## Configure

- Fill `module.json` with the module identity and compatibility metadata
- Fill `resources.json` with paths, env vars, ports, devices, and capabilities the module owns
- Fill `runtime.json` with build, compose, bootstrap, management, status, and inputs

## Reconfigure

- Update the JSON contract files
- Re-run future validators once they exist
- Rebuild or restart affected agents if the module changes runtime behavior

## Validate

- Confirm `module.json`, `resources.json`, and `runtime.json` are valid JSON
- Confirm all referenced scripts and paths exist
- Confirm exclusive resources do not conflict with other modules

## Troubleshoot

- Check for missing required fields in the JSON contract files
- Check for duplicate resource ownership with other modules
- Check referenced bootstrap scripts and helper scripts exist

## Files

- `module.json`
- `resources.json`
- `runtime.json`
- `instructions.md`
- `README.md`
- `bootstrap.sh` (optional implementation hook)

## Side Effects

- Depends entirely on the module implementation you add

## Rollback

- Remove the module from any agent composition
- Remove module-specific runtime/config references if they were added manually
