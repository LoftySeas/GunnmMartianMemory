# 多语言入门

[English](../en/multilingual.md) · [示例文件](../../examples/multilingual/README.md)

用两行短句验证新字符能否正确编码、写入字库并在应用补丁后读回。准备一份仓库源码和 Python 3.11 或更高版本即可。样例使用虚构数据，可离线运行，无需游戏镜像或模拟器。

## 复现参考结果

在仓库根目录执行。macOS 或 Linux 使用下面的命令。

```sh
PYTHONPATH=src python3 examples/multilingual/probe.py --check --keep outputs/starter
```

Windows 使用 PowerShell。

```powershell
$env:PYTHONPATH = "src"
py -3 examples/multilingual/probe.py --check --keep outputs/starter
```

在浏览器里打开 `outputs/starter/report.html`。每次运行请指定新目录。省略 `--keep outputs/starter` 即可在临时目录中完成验证。如果已从当前源码安装工具，可以省略 `PYTHONPATH` 设置。

![每个版本从补丁还原结果中读回的四个 13 × 13 字形](../assets/multilingual-glyphs.svg)

| 版本 | 第 1 条 | 第 2 条 | 按码位排列的字形 |
| --- | --- | --- | --- |
| 繁体中文（`zh-Hant`） | `開-{br}-門` | `日月` | 開 門 日 月 |
| 西班牙语（`es`） | `¿SÍ?-{br}-¡SÍ!` | `AÑO` | ¿ Í ¡ Ñ |

两个版本从同一份合成底稿分别构建。程序从各自的 ZIP 解出 BPS 补丁并应用，比较还原结果与构建产物的 SHA-256，再读回对白字节、词条顺序、KNJ 码位和 TIM 点阵。样例中的 `-{br}-` 写成 `62 72` 两个字节。加上 `--check` 后，所有结果还须与[参考记录](../../examples/multilingual/results.json)一致。

成功时会看到两次 `2 entries, 4 masks, ZIP round trip OK` 和一次 `3 negative controls rejected`。上图展示放大的测试点阵。合成底稿无法启动游戏，实际换行、菜单、可读性和游戏内语言切换仍待验证。

## 换成自己的字符

先试[法语样例](../../examples/multilingual/fr.json)，它只映射了一个 `É`。Windows 用户在上面的 PowerShell 窗口中把 `PYTHONPATH=src python3` 换成 `py -3` 即可。

```sh
PYTHONPATH=src python3 examples/multilingual/probe.py --cases examples/multilingual/fr.json --keep outputs/french
```

1. 查看 `outputs/french/report.html` 和 `outputs/french/locales/fr/` 中生成的文件。第一条对白的字节应为 `81 40 62 72 54 81 40`。
2. 将 `fr.json` 复制到 `outputs/mine.json`，修改语言标记。保留两条短句，第一条中间保留一个 `-{br}-`，第二条不用标签。用 NFC 规范化文本。
3. 在 `glyphs` 给每个用到的非 ASCII 字符画一个 11 × 11 图案。`#` 表示亮点，`.` 表示空白。程序会在四周各补一个像素。每种语言可以测试 1 至 4 个不同字符，按文件顺序分配到 `8140–8143`。
4. 将上一条命令的参数改为 `--cases outputs/mine.json --keep outputs/mine` 再运行。自定义样例时省略 `--check`。需要多个字形时可参照[两组原始样例](../../examples/multilingual/cases.json)。

## 样例能检出的三个错误

| 被拒绝的输入 | 处理方法 |
| --- | --- |
| 两个字符共用同一码位 | 每个字符分配独立码位。 |
| 仅映射 `Ñ`，却传入 `N` 加 `U+0303` | 查表前先做 NFC 规范化，否则需要单独处理组合波浪号。 |
| 删去 `-{br}-` 后仍沿用原签名 | 先核对原控制符顺序。直接重签可能掩盖误删。 |

## 进入真实场景前

先选一个能重复抵达的场景，记录版本、资源名、key、页码和触发方式。样例码位仅供测试。分配真实码位前，核对当前场景的 KNJ 码表和所有共用 TIM 字位的词条。使用授权明确的字形，检查容器字节上限，再进游戏查看重音、换行、翻页箭头和选项。游戏镜像、存档和提取的原文留在本地。

[语言包](text-language.md) · [字库和界面](font-ui.md) · [截图复查](recheck.md)
