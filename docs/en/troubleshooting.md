# Troubleshooting

[简体中文](../zh-CN/troubleshooting.md)

## `image size is not a multiple of 2352`

The input is not a raw Mode2/2352 track. Check the CUE and conversion method.
Do not pad the file manually.

## `PVD volume-space size does not match`

The image may contain multiple tracks, a header, or a damaged ISO filesystem.
Use a verified single-track dump and rerun `disc inspect`.

## `source hash mismatch`

The language row came from another base or the source container changed. Export
again; do not replace the recorded hash by hand.

## `control signature mismatch`

The ordered `-{...}-` tag list changed. Review the layout or runtime command
change explicitly, then regenerate the signature through the export/import
workflow.

## `repacked dialogue exceeds its fixed extent`

Shorten the target, adjust reviewed control layout, or use a separately proven
relocation design. The text compiler never truncates text automatically.

## `pipeline lock exists`

Read `pipeline status`. If the run is known to be interrupted and the project
configuration is unchanged, use `pipeline resume`. Do not delete the lock to
silence a running process.

## Boundary check fails on an intentional diagram

Add only original PNG/SVG media to `public-boundary.toml` with exact SHA-256,
source, and license. A provenance entry is not an exception for game captures.

