# Mode2/2352 disc and ISO9660

[简体中文](../zh-CN/disc.md)

**Verified:** the reader accepts one raw Mode2/2352 track. A CUE file must
name exactly one `MODE2/2352` binary track. CHD is detected outside this core;
convert it losslessly to BIN/CUE before use.

![Mode 2 Form 1 byte layout](../assets/mode2-sector.svg)

| Region | Raw offset | Bytes | Rule |
|---|---:|---:|---|
| Sync | `0x000` | 12 | `00 FF×10 00` |
| Address and mode | `0x00C` | 4 | BCD MSF and mode 2 |
| Duplicated subheader | `0x010` | 8 | copies must match; Form 2 is rejected |
| ISO user data | `0x018` | 2,048 | file and directory bytes |
| EDC | `0x818` | 4 | regenerated after every edit |
| ECC P/Q | `0x81C` | 276 | regenerated after every edit |

![ISO9660 extent relationship](../assets/iso-extent.svg)

The inventory validates both-endian LBA and size fields and rejects extents
outside the image. Fixed replacement requires exactly the original file size.
Relocation appends new raw sectors, patches both endian directory fields, and
updates the primary volume descriptor's sector count.

```powershell
gunnm-mm disc inspect input/game.cue --output local/disc.json
gunnm-mm disc extract input/game.cue --output-dir local/extracted --include /DIALOG.LDP
gunnm-mm disc verify output/game.bin --output local/verify.json
```

No command modifies the input image in place.

