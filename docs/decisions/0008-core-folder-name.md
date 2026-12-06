# 0008 – Core folder name

Date: 2026-12-06
Status: Accepted

## Context

The parent platform needs a top-level folder. The natural name was `platform/`. But `platform` is a Python standard library module. A package with the same name would hide it and break libraries that use `import platform`.

## Decision

Name the parent platform folder `core/`.

## Why

- No clash with any Python standard library module.
- Short and clear: core is what every app depends on.
- The frontend alias `@core` reads well.

## Consequences

- Backend imports use `core.backend...`, for example `from core.backend.database import Base`.
- Scripts run as modules: `python -m core.scripts.seed_super_admin`.
- In docs and talks we still call it "the parent platform", but the folder is `core/`.
