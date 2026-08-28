# Static and runtime verification

[简体中文](../zh-CN/verification.md)

Static success requires all of the following:

1. The input hash matches the project lock.
2. ISO records and extents are internally consistent.
3. Source payload hashes and ordered control signatures match.
4. Encoded entries fit their container.
5. KNJ/TIM mappings and capacity pass.
6. Every changed sector has valid EDC/ECC.
7. Compiled payloads are read back from the final image byte-for-byte.

```mermaid
flowchart TD
    A[Locked input] --> B{Disc structure valid?}
    B -- no --> X[Stop without output replacement]
    B -- yes --> C{Text and font gates pass?}
    C -- no --> X
    C -- yes --> D[Patch a temporary image]
    D --> E{All EDC and ECC valid?}
    E -- no --> X
    E -- yes --> F{Final payload readback matches?}
    F -- no --> X
    F -- yes --> G[Atomic output replacement]
```

Use an explicit interruption to test recovery:

```powershell
gunnm-mm pipeline run --project local/project.toml --stop-after compile-text
gunnm-mm pipeline status --project local/project.toml
gunnm-mm pipeline resume --project local/project.toml
```

## Runtime evidence

![Abstract runtime font-page loading](../assets/runtime-pages.svg)

**Experimental:** a screenshot alone cannot prove scene identity, active font
page, or source-image hash. A strong runtime record binds the image SHA-256,
loaded container hash, active KNJ/TIM page hash, text key, emulator version,
and captured frame. Scene recognition or demo-video appearance is never a
sufficient gate.

