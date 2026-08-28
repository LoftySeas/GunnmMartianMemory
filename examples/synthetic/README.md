# Deterministic synthetic project

This example is generated rather than committed as a disc image. It contains
only fictional text and an abstract 13×13 glyph.

```powershell
py -3 -m gunnm_mm.synthetic .demo
gunnm-mm doctor --project .demo/gunnm-project.x-orbit.toml
gunnm-mm pipeline run --project .demo/gunnm-project.x-orbit.toml
gunnm-mm disc verify .demo/dist/synthetic-x-orbit.bin
```

Repeat with `gunnm-project.x-relay.toml` to prove that the same profile and
pipeline accept a second BCP 47 language pack.

