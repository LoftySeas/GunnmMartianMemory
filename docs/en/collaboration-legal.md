# Collaboration, new locales, and legal boundary

[简体中文](../zh-CN/collaboration-legal.md)

## Add a locale

1. Create `locales/<BCP47>/manifest.json` from the published schema.
2. Export rows from your own local extraction.
3. Keep stable keys and source hashes unchanged.
4. Translate directly from the source you are authorized to use.
5. Record terminology in the locale glossary.
6. Validate text, controls, encoding, and font capacity before building.

```mermaid
flowchart LR
    A[Local source extraction] --> B[Data-free stable keys]
    B --> C[Locale work package]
    C --> D[Local or hosted review]
    D --> E[Validated import]
    E --> F[Private build]
    F --> G[Publish tools and reports only]
```

The public repository ships fictional language rows only. Real source and
target corpora stay in a contributor-controlled private workspace.

## Collaboration adapters

ParaTranz, Crowdin, Weblate, and other platforms should be adapters around the
same JSONL contract. An adapter must preserve stable keys, source hashes,
control signatures, status, and locale. Tokens are read from process or user
environment variables and never written into project configuration, logs, or
fixtures.

The stable core does not select one translation service. Platform-specific
upload, download, conflict resolution, and account permissions remain
experimental until covered by a synthetic round trip.

## Copyright and clean-room boundary

This repository describes formats and interoperability. It does not distribute
the copyrighted game, a substitute for it, or a complete translation patch.
Contributors must provide their own legally obtained input and follow local
law. Do not submit data merely because it is publicly downloadable elsewhere.

The boundary gate scans file types, magic bytes, sensitive fields, credentials,
machine paths, suspicious record keys, media provenance, and reachable Git
history. It reduces accidental publication risk; it is not legal advice.

