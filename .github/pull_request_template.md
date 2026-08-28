## Change

Describe the stable, inferred, or experimental behavior changed.

## Public-data boundary

- [ ] No game image, extracted resource, complete script/translation, save state, screenshot, BIOS, credential, or workstation identity is included.
- [ ] New media has source, license, and SHA-256 in `public-boundary.toml`.

## Verification

- [ ] `python -m unittest discover -s tests -v`
- [ ] `python scripts/check_public_boundary.py`
- [ ] `npm run docs:check` when documentation or diagrams changed
- [ ] Synthetic end-to-end command and output hash are included when behavior changed

