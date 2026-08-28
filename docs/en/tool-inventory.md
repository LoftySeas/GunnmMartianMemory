# Legacy tool inventory

[简体中文](../zh-CN/tool-inventory.md) · [machine-readable CSV](../tool-inventory.csv)

The preserved private snapshot contained 237 Python files under `tools/`:

| Decision | Count | Meaning |
|---|---:|---|
| `stable` | 8 | behavior was ported into the tested `gunnm-mm` core |
| `experimental` | 169 | useful research helper, not a v0.1 API |
| `private-research` | 53 | touches real corpora, services, emulator state, or runtime evidence |
| `third-party` | 7 | upstream font utility; do not treat as project-authored code |

The CSV records each path, I/O class, data-exposure category, detected
dependencies, matching tests, evidence references, public replacement, and
migration decision. It contains filenames and classifications only—no source
or translation corpus.

Classification is conservative. `experimental` does not mean defective; it
means that the tool has not met the public stable-core requirements. Private
research remains preserved in the private archive and can be promoted later
through fictional fixtures and cross-platform tests.

