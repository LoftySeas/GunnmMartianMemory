# Mode2/2352 镜像与 ISO9660

[English](../en/disc.md)

**已验证：**读取器支持单轨 Mode2/2352 原始镜像。CUE 必须只描述一个
`MODE2/2352` 二进制轨道。稳定核心不直接读取 CHD；请先无损转换为 BIN/CUE。

![Mode 2 Form 1 字节布局](../assets/mode2-sector.svg)

| 区域 | 原始偏移 | 字节数 | 约束 |
|---|---:|---:|---|
| 同步头 | `0x000` | 12 | `00 FF×10 00` |
| 地址和模式 | `0x00C` | 4 | BCD MSF 和模式 2 |
| 双份子头 | `0x010` | 8 | 两份必须一致；拒绝 Form 2 |
| ISO 用户数据 | `0x018` | 2,048 | 文件与目录数据 |
| EDC | `0x818` | 4 | 每次修改后重新生成 |
| ECC P/Q | `0x81C` | 276 | 每次修改后重新生成 |

![ISO9660 extent 关系](../assets/iso-extent.svg)

清单读取会校验 LBA 和大小的大小端副本，并拒绝越过镜像边界的 extent。固定替换要求
文件大小完全不变；重定位会追加新的原始扇区、修补目录记录中的两份字段，并更新主卷
描述符中的扇区总数。

```powershell
gunnm-mm disc inspect input/game.cue --output local/disc.json
gunnm-mm disc extract input/game.cue --output-dir local/extracted --include /DIALOG.LDP
gunnm-mm disc verify output/game.bin --output local/verify.json
```

所有命令都不会原地修改输入镜像。

