# Try a new language

[简体中文](../zh-CN/multilingual.md) · [Example files](../../examples/multilingual/README.md)

Use two short lines to check how your characters survive encoding, font injection and patching. You need a checkout of this repository and Python 3.11 or later. The example uses a fictional disc and runs offline without an emulator.

## Reproduce the reference

From the repository root, run the following in macOS or Linux.

```sh
PYTHONPATH=src python3 examples/multilingual/probe.py --check --keep outputs/starter
```

On Windows, use PowerShell.

```powershell
$env:PYTHONPATH = "src"
py -3 examples/multilingual/probe.py --check --keep outputs/starter
```

Open `outputs/starter/report.html` in a browser. Use a new directory each time, or omit `--keep outputs/starter` to run in a temporary directory. If you already installed the tools from this checkout, you can skip setting `PYTHONPATH`.

![Readback of the four 13 × 13 masks for each build](../assets/multilingual-glyphs.svg)

| Build | First entry | Second entry | Glyphs in slot order |
| --- | --- | --- | --- |
| Traditional Chinese (`zh-Hant`) | `開-{br}-門` | `日月` | 開 門 日 月 |
| Spanish (`es`) | `¿SÍ?-{br}-¡SÍ!` | `AÑO` | ¿ Í ¡ Ñ |

Each row is a separate build from the same synthetic base. The program unpacks each BPS patch from its ZIP, applies it, and compares the resulting SHA-256 with the build. It reads back the dialogue bytes, entry order, KNJ slots and TIM pixels. In this fixture `-{br}-` becomes the two bytes `62 72`. With `--check` the full result must match [the saved reference](../../examples/multilingual/results.json).

Expect `2 entries, 4 masks, ZIP round trip OK` twice and `3 negative controls rejected`. The picture shows enlarged pixel masks. The fixture cannot boot. Actual line wrapping, menus, readability and in-game language switching remain untested.

## Change one character

Try the [French example](../../examples/multilingual/fr.json) first. It maps only `É`. Keep the same PowerShell environment on Windows and replace `PYTHONPATH=src python3` with `py -3`.

```sh
PYTHONPATH=src python3 examples/multilingual/probe.py --cases examples/multilingual/fr.json --keep outputs/french
```

1. Inspect `outputs/french/report.html` and the generated files under `outputs/french/locales/fr/`. The first payload should read `81 40 62 72 54 81 40`.
2. Copy `fr.json` to `outputs/mine.json` and change the locale key. Keep two short lines with one `-{br}-` in the first and no tags in the second. Use NFC text.
3. Draw each distinct non-ASCII character in `glyphs` using eleven rows of eleven cells. Use `#` for ink and `.` for blank. The program adds a one-pixel border. The fixture assigns one to four glyphs in file order to slots `8140–8143`.
4. Repeat the last command with `--cases outputs/mine.json --keep outputs/mine`. Leave out `--check` for custom input. See [both reference cases](../../examples/multilingual/cases.json) for multiple glyphs.

## Three mistakes the example checks

| Rejected input | How to fix it |
| --- | --- |
| Two characters share one code | Give each character its own slot. |
| `N` + `U+0303` with only `Ñ` mapped | Normalize to NFC before lookup. The combining tilde needs separate handling otherwise. |
| `-{br}-` removed while keeping the original signature | Check the intended control sequence before signing. Re-signing alone can hide an accidental deletion. |

## Before testing a real scene

Choose a reproducible scene. Record the build, resource name, key, page and trigger. Check the active KNJ table and all other users of each TIM slot before assigning a code. The sample codes are specific to this fixture. Use licensed glyphs, check container capacity, then inspect accents, wrapping, arrows and choices in the game. Keep disc images, saves and extracted text local.

[Language packs](text-language.md) · [Fonts and UI](font-ui.md) · [Screenshot review](recheck.md)
