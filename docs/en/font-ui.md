# TIM/KNJ fonts and system UI

[简体中文](../zh-CN/font-ui.md)

![TIM and KNJ lookup](../assets/font-layout.svg)

**Verified:** the core supports the game's four-plane 4bpp TIM organization.
Each visual 13×13 cell carries four independent one-bit glyphs. KNJ stores
little-endian 16-bit character codes in glyph-index order.

```powershell
gunnm-mm font inspect local/FONT.KNJ local/FONT.TIM
gunnm-mm font extract local/FONT.KNJ local/FONT.TIM 8140 local/glyph.json
gunnm-mm font inject local/FONT.KNJ local/FONT.TIM 8140 local/glyph.json local/FONT-new.TIM
gunnm-mm font validate local/FONT.KNJ local/FONT-new.TIM
```

Validation rejects duplicate nonzero codes, KNJ tables larger than TIM
capacity, malformed 4bpp structures, non-13×13 bitmaps, and mappings whose
codes are absent from KNJ.

```mermaid
graph LR
    T[Target text] --> C[Required code points]
    C --> M[Character-to-code map]
    M --> K[KNJ slot]
    K --> P[Cell and bit plane]
    P --> I[13×13 TIM bitmap]
    I --> V[Round-trip validation]
```

## System UI

System UI is not one homogeneous text table. Entries can live in dialogue-like
containers, executable slots, or textures. v0.1 documents the distinction but
does not promise a universal UI compiler. A UI adapter becomes stable only
after it proves source location, byte capacity, font route, final-image
readback, and a deterministic render comparison using fictional tests.

Texture text must be treated as an image asset, not silently presented as a
string. Executable slots must preserve unrelated bytes and reject ambiguous
duplicate occurrences.

