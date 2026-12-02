## 1. patch_snapcraft.py

- [x] 1.1 Add the allowed top-level directory set and reject targets outside it at any depth; keep rejecting depth-1 targets, with a message saying it's the skills' rule
- [x] 1.2 Reject targets under `/snap/<name>` when `<name>` isn't the manifest's `name:`
- [x] 1.3 Reject bind sources that don't start with `$SNAP` (then `/` or end), `$SNAP_DATA` or `$SNAP_COMMON`
- [x] 1.4 Move validation after the manifest loads; reject targets nested with an existing or earlier layout in either direction
- [x] 1.5 Name the violated rule in each warning; update the module docstring and the source link to snapd's `snap/validate.go`
- [x] 1.6 Tests: `/usr/lib/...` and `/usr/bin/xkbcomp` accepted; `/nix/store`, `/data/db`, `/tmp/x`, `/run/x` rejected; `$XDG_RUNTIME_DIR` source rejected; nested rejected; `/snap/other/x` rejected and `/snap/<self>/x` accepted; reapply is idempotent

## 2. References

- [x] 2.1 `snapcraft-author/references/snapcraft-reference.md` Layouts: snapd's rule table (with the commit checked), the skills' extra rule, the pack-time note; fix the `/tmp` example
- [x] 2.2 `snapcraft-author/SKILL.md` error table: correct the off-limits row; add rows for the top-level, source and nesting errors and the pack-time "source must exist" error
- [x] 2.3 `snap-oci-analyzer/references/layout-constraints.md`: rule 3 becomes the top-level-directory rule at any depth; add the source and nesting rules; fix the quick reference (`/nix/store`, `/data/db`); replace the runtime-only warning with the pack-time note; source link to snapd
- [x] 2.4 `snap-oci-analyzer/references/analysis-checklist.md`: check its layout items against the corrected rules

## 3. Specs, versions and verification

- [x] 3.1 Run `openspec validate layout-rules-from-snapd --strict`, apply the delta and archive the change
- [x] 3.2 Run the snapcraft-author tests
- [x] 3.3 Bump skill versions: minor for snapcraft-author, patch for snap-oci-analyzer
