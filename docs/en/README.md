# Technical guide

[简体中文](../zh-CN/README.md)

This guide separates three evidence levels:

- **Verified:** exercised by a synthetic fixture or a byte-level test.
- **Inferred:** supported by reverse-engineering evidence but not promised as a stable API.
- **Experimental:** requires a local game image, emulator state, or environment-specific procedure.

```mermaid
flowchart LR
    A[Legally obtained local disc] --> B[Inspect and hash]
    B --> C[Extract selected files]
    C --> D[Validate language pack]
    D --> E[Compile dialogue]
    C --> F[Build TIM and KNJ font]
    E --> G[Patch Mode2 sectors]
    F --> G
    G --> H[EDC and ECC verification]
    H --> I[Read payloads back]
    I --> J[Local runtime check]
    J -. experimental .-> K[Automated evidence]
```

The stable v0.1 pipeline ends after readback. Runtime checks remain local and
do not determine whether the static pipeline succeeded.

## Guide map

1. [Architecture and project contract](architecture.md)
2. [Mode2/2352 disc and ISO9660](disc.md)
3. [Dialogue containers and language packs](text-language.md)
4. [TIM/KNJ fonts and system UI](font-ui.md)
5. [Static and runtime verification](verification.md)
6. [Collaboration, new locales, and legal boundary](collaboration-legal.md)
7. [Experimental modules](experiments.md)
8. [Troubleshooting](troubleshooting.md)
9. [Legacy tool inventory](tool-inventory.md)

Run the fully fictional example first:

```powershell
py -3 -m pip install .
py -3 -m gunnm_mm.synthetic .demo
gunnm-mm pipeline run --project .demo/gunnm-project.x-orbit.toml
```
