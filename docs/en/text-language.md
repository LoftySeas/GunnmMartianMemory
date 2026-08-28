# Dialogue containers and language packs

[简体中文](../zh-CN/text-language.md)

![Dialogue block byte layout](../assets/ldp-layout.svg)

The stable parser locates a sector-aligned block, validates every offset and
serialized size, and requires zero-only gaps and padding. A no-op parse and
serialize must be byte-identical.

## Language row

Each JSONL record contains a stable `container|entry` key, the SHA-256 of the
source payload, target text, status, locale, and a control signature. It does
not require English or any other intermediate language.

```json
{"key":"DIALOG.LDP|1","source_sha256":"0000000000000000000000000000000000000000000000000000000000000000","target":"ORBIT-{br}-READY","status":"draft","control_signature":"replace-after-edit","locale":"x-example"}
```

The hash above is intentionally invalid. Generate real local rows with:

```powershell
gunnm-mm text export local/DIALOG.LDP local/dialogue.jsonl --locale x-example
gunnm-mm text sign local/dialogue.jsonl local/dialogue-signed.jsonl
gunnm-mm text validate local/DIALOG.LDP local/dialogue-signed.jsonl
```

## Readable control representation

`-{...}-` wrappers make runtime command bodies visible to reviewers. The
compiler removes the wrappers. `BL*` layout annotations are omitted except for
the literal `BL1601` runtime command. The ordered tag list is hashed; editing a
tag without signing the edited work package and reviewing the change is rejected.

```mermaid
stateDiagram-v2
    [*] --> untranslated
    untranslated --> draft: translate from owned source
    draft --> reviewed: language review
    reviewed --> approved: release decision
    draft --> draft: revise text or layout
    reviewed --> draft: source or term changed
    approved --> draft: source hash changed
```

Status expresses review maturity, not whether a row fits the container. Source
hash, control signature, encoding, and capacity are independent hard gates.

## Multiple locales

Each locale has its own `manifest.json`, dialogue and system-UI JSONL,
glossary, and optional font updates. The same technical profile is reused.
BCP 47 tags are directory names; private fictional fixtures use `x-*` tags.
