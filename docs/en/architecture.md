# Architecture and project contract

[简体中文](../zh-CN/architecture.md)

The stable core is deliberately small. It does not import modules from a
private research checkout and it never discovers a disc image implicitly.

```mermaid
sequenceDiagram
    participant User
    participant CLI as gunnm-mm
    participant Project as project TOML
    participant Disc as Mode2 image
    participant Work as local workdir
    User->>CLI: pipeline run --project ...
    CLI->>Project: load paths and expected SHA-256
    CLI->>Disc: verify format and base hash
    CLI->>Work: write inventory and extraction manifest
    CLI->>Work: compile text and font to temporary files
    CLI->>Disc: create a separate patched output
    CLI->>Disc: regenerate and verify EDC/ECC
    CLI->>Work: record output hashes and final readback
    CLI-->>User: completed static state
```

## Configuration

`gunnm-project.toml` is local and ignored by Git. The checked-in
`gunnm-project.example.toml` contains placeholders only. A project locks:

- a technical game profile;
- input image path and SHA-256;
- BCP 47 locale and language files;
- ISO paths for dialogue and font resources;
- work and output directories.

Run `gunnm-mm doctor` before building. An empty or incorrect base hash is a
hard failure, not a warning.

## Atomic stages

Each stage writes a hash ledger to `.gunnm-work*/pipeline-state.json`. Outputs
are written to temporary files and replaced only after validation. An
interrupted run keeps `pipeline.lock.json`; `pipeline resume` accepts it only
when the project configuration hash is unchanged and reuses completed outputs
whose hashes still match.

