# TIM/KNJ 字体与系统 UI

[English](../en/font-ui.md)

![TIM 与 KNJ 查询关系](../assets/font-layout.svg)

**已验证：**稳定核心支持本游戏使用的四平面 4bpp TIM 组织。每个可见的 13×13
单元格通过四个位平面存放四个独立字形；KNJ 按字形索引顺序保存小端 16 位字符编码。

```powershell
gunnm-mm font inspect local/FONT.KNJ local/FONT.TIM
gunnm-mm font extract local/FONT.KNJ local/FONT.TIM 8140 local/glyph.json
gunnm-mm font inject local/FONT.KNJ local/FONT.TIM 8140 local/glyph.json local/FONT-new.TIM
gunnm-mm font validate local/FONT.KNJ local/FONT-new.TIM
```

验证会拒绝重复的非零编码、超过 TIM 容量的 KNJ、损坏的 4bpp 结构、非 13×13
位图，以及 KNJ 中不存在的映射编码。

```mermaid
graph LR
    T[目标文本] --> C[所需字符]
    C --> M[字符到编码映射]
    M --> K[KNJ 槽位]
    K --> P[单元格与位平面]
    P --> I[13×13 TIM 位图]
    I --> V[回环验证]
```

## 系统 UI

系统 UI 并不是一张统一字符串表。内容可能位于对话式容器、可执行文件槽位或纹理。
v0.1 只正式说明分类，不承诺万能 UI 编译器。一个 UI 适配器只有在虚构测试中证明
来源位置、字节容量、字体路由、最终镜像回读和确定性渲染比对后，才能转为稳定功能。

纹理文字必须作为图像资源处理，不能伪装成普通字符串。可执行文件槽位必须保持无关
字节不变，并拒绝无法消歧的重复字符串。

