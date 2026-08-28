# Public repository and v0.1.0 release checklist

Remote operations are intentionally excluded from the implementation commit.
Complete this checklist immediately before changing GitHub state.

## Preserve and confirm the private archive

- [ ] Verify the local Git Bundle and its SHA-256.
- [ ] Verify the binary worktree patch and untracked-file hash ledger.
- [ ] Confirm the current remote repository is private while authenticated.
- [ ] Confirm the private repository contains the expected branches, tag, Issues, and default branch.
- [ ] Rename it to `GunnmMartianMemory-private` and confirm it remains private.

If visibility cannot be proved, stop. Do not create or expose the public remote.

## Validate the clean public candidate

- [ ] `git status --short` contains only intended public files.
- [ ] `python scripts/check_public_boundary.py` passes with full history.
- [ ] Unit and two-locale synthetic end-to-end tests pass on Windows and Ubuntu.
- [ ] Mermaid, SVG, links, and bilingual mirrors pass.
- [ ] wheel and source distribution install in a clean environment.
- [ ] `git log --all` contains only the clean public history.
- [ ] No remote points to the private repository.

## Create the public repository

- [ ] Create a new public `GunnmMartianMemory` repository with no generated README or license commit.
- [ ] Add the new empty remote and inspect its URL before pushing.
- [ ] Push `main` normally; do not force-push private history.
- [ ] Enable branch protection and required CI jobs.
- [ ] Verify the public Git tree and downloadable archives with the boundary scanner.

## Release candidate

- [ ] Run the manual release-candidate workflow.
- [ ] Inspect wheel, source archive, fictional fixture, docs/schema archive, and `SHA256SUMS`.
- [ ] Confirm no real game or translation data appears in any archive.
- [ ] Create `v0.1.0` and attach only the inspected artifacts.

