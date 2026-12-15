# Review a capture and package a delta

[简体中文](../zh-CN/recheck.md)

For translation review, sign in to the [Chinese project](https://paratranz.cn/projects/20482), open the entry and expand Context. Scroll to the top of the editor and click a picture to enlarge it. Read left to right, top to bottom. Check the meaning against the Japanese source. Each capture represents the version shown at capture time.

## Review one entry (experimental)

Install from the repository root with Python 3.11 or newer using `python -m pip install .`. Keep inputs and reports in a private directory outside the repository. Replace 123 with the numeric ID in the copied entry link.

```sh
python -m gunnm_mm.recheck --project 20482 --id 123 --page 2 --output review.html
```

Enter your own token at the hidden prompt or use PARATRANZ_TOKEN. The command reads one entry. The browser loads hosted images from ParaTranz when you open the report. Omit --page for all labeled captures. A missing page produces a list of available pages. Text remains available for entries without pictures.

Alternatively use an exported JSON entry or array with key, original, translation and context. The key below is fictional. Save a complete proposal as UTF-8 with its original controls. Play the intended build to the same branch and dialogue, wait for text and cursor to settle, and save a local PNG.

```sh
python -m gunnm_mm.recheck --export entries.json --key "demo|4" --page 2 --capture current.png --proposal proposal.txt --output compare.html
```

Inspect text continuity, frame edges, arrows and selection positions. Repagination may change which lines appear on each page. The sheet compares the sequence of controls and labels the supplied image separately. It never launches an emulator, renders your proposal into the game or uploads your screenshot. Keep the HTML private because it embeds text and the optional local capture. Report the build, page, observation and suggested correction in the entry comments.

## Package local single-track MODE2/2352 images

For the Chinese R11 candidate, use English v0.19 as the source and a separately compiled Chinese build as the target. Confirm both SHA-256 values against your build records and replace the placeholders. Choose a new output directory.

```sh
python -m gunnm_mm.delta create base.bin translated.bin delivery --name translation --source-sha256 SOURCE_HASH --target-sha256 TARGET_HASH
```

The tool creates a linear BPS patch, applies it to a temporary file and verifies the target digest. The output includes the patch, a single-track CUE, manifest.json and a ZIP containing those three files. Round-trip checks establish binary identity only. Check translation quality and runtime behavior separately. Deltas can contain changed game data. Keep them local and confirm your distribution rights. This repository accepts tools and synthetic tests only.

## Apply a package created here

Check the archive digest against a trusted source and unpack it in a fresh delivery directory, retaining filenames. Supply your own matching base.

```sh
python -m gunnm_mm.delta apply base.bin delivery/translation.bps
```

Open the matching CUE after application. Existing BIN files are preserved. The tool checks three SHA-256 values and the three BPS checksums. The decoder supports the metadata-free SourceRead and TargetRead subset emitted here, with a maximum target of 1 GiB. See the [BPS specification](https://github.com/Sir-Walrus/Flips/blob/master/bps_spec.md).
