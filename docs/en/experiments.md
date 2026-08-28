# Experimental modules

[简体中文](../zh-CN/experiments.md)

Experimental modules are deliberately outside the `gunnm-mm` stable command
namespace. Their source may be published only when it is data-free and their
limitations are explicit.

| Area | Present evidence | Known blocker | Promotion requirement |
|---|---|---|---|
| System UI adapters | Private static and visual studies | sources span executable slots and textures | fictional fixtures for each storage class and final-image readback |
| Collaboration sync | private service integration | network state, permissions, and conflict semantics | credential-free mocked round trip plus explicit conflict tests |
| DuckStation runtime checks | environment-specific prototypes | input focus, demo playback, scene identity, pause state | memory gates and deterministic frame capture without visual scene guessing |
| Scene jumping | private reverse-engineering probes | scene state has dependencies beyond a map identifier | synthetic state model and reversible validation on a user-owned image |
| Continuous evidence rendering | private prototypes | screenshots alone cannot bind active font data | bind image, payload, font-page, and frame hashes in one record |

```mermaid
stateDiagram-v2
    [*] --> private_research
    private_research --> experimental: data-free source and limitations
    experimental --> stable_candidate: fictional end-to-end tests
    stable_candidate --> stable: cross-platform API and documentation
    experimental --> private_research: hidden dependency discovered
    stable_candidate --> experimental: validation failure
```

Experiments are not installed by the v0.1 wheel. They must not be invoked by
the default static pipeline.

