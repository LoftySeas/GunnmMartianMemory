# Gunnm: Martian Memory multilingual translation tools

[简体中文](README.zh-CN.md)

This repository documents and packages a reproducible, data-free translation
pipeline for the PlayStation game *Gunnm: Martian Memory*. It contains tools,
synthetic fixtures, and technical tutorials. It does **not** contain game
images, extracted game files, complete scripts, translations, BIOS files,
save states, or emulator binaries.

> **Maturity:** v0.1 provides a verified static core for Mode2/2352 disc,
> dialogue-container, and TIM/KNJ font operations. Runtime automation and
> collaboration adapters remain explicitly experimental.

[Try a new language without a game image](docs/en/multilingual.md). Test Traditional Chinese and Spanish glyphs, then adapt a one-character French example.

[Review screenshots and build verified BPS deltas](docs/en/recheck.md)

## Quick start

```powershell
py -3 -m pip install .
py -3 -m gunnm_mm.synthetic .demo
gunnm-mm doctor --project .demo/gunnm-project.x-orbit.toml
gunnm-mm pipeline run --project .demo/gunnm-project.x-orbit.toml
gunnm-mm disc verify .demo/dist/synthetic-x-orbit.bin
```

The generated `.demo` project is entirely fictional. See the
[English documentation](docs/en/README.md) or
[简体中文文档](docs/zh-CN/README.md) for the architecture and data contracts.

## Public-data boundary

Bring your own legally obtained disc image and keep it outside Git. Local
project configuration, generated images, extracted files, and language work
packages are ignored by default. Run the repository boundary gate before each
commit:

```powershell
py -3 scripts/check_public_boundary.py
```

## License

Code is MIT licensed. Original documentation and diagrams are CC BY 4.0.
Third-party game content and marks are not licensed by this repository.

