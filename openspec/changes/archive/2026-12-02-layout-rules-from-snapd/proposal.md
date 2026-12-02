## Why

The skills give three different accounts of which layouts snapd accepts:

- **The snapcraft reference, the snapcraft-author error table and the snapcraft-author
  spec** say `/bin`, `/sbin`, `/lib`, `/lib64`, `/usr/bin`, `/usr/sbin` and `/usr/lib`
  are off-limits. snapd allows all of them. The official Ubuntu Core examples
  (`canonical/iot-example-graphical-snap`) depend on `/usr/lib/$TRIPLET/gtk-3.0` and
  `/usr/bin/xkbcomp`. The same lists also leave out paths snapd does reject: `/tmp`,
  `/home`, `/media`, `/var/snap`, `/var/lib/snapd`, `/lost+found`, and the firmware and
  module directories. The reference's own example lays out `/tmp/my-app` from
  `$XDG_RUNTIME_DIR`, which fails twice.
- **`patch_snapcraft.py` and the OCI `layout-constraints.md`** use snapd's subtree list
  correctly, but they check only for new top-level directories at depth 1. snapd rejects
  any path whose top-level directory isn't already in the base, so `/nix/store` and
  `/data/db` (both common in container images) pass the patcher and then fail in snapd.
  The patcher also never checks bind sources, or layouts nested under other layouts.
- **`layout-constraints.md` says layout errors appear only at runtime.** Current snapd
  checks them in `snap pack`, which snapcraft runs, and also checks that `$SNAP` sources
  exist in the snap as the right kind (directory or file).

The authority is snapd's `snap/validate.go` (`ValidateLayoutAll`, `layoutRejectionList`,
`ValidateLayout`) and `snap/pack/pack.go` (`validateLayoutPaths`).

## What Changes

- **One rule set, taken from snapd**, written once per skill that needs it:
  1. Reject the subtrees snapd rejects.
  2. The top-level directory must be one snapd allows.
  3. No paths under another snap's `/snap/<name>`.
  4. No layout under another layout.
  5. Bind and symlink sources start with `$SNAP`, `$SNAP_DATA` or `$SNAP_COMMON`.
  6. Each entry uses exactly one of `bind`, `bind-file`, `symlink` or `type: tmpfs`.
  7. `$SNAP` sources must exist in the snap.

  One extra rule is kept on purpose: the skills don't lay out a whole top-level
  directory such as `/usr`.
- **`patch_snapcraft.py` enforces rules 1–5**, checking against the layouts already in the
  manifest. It keeps its warn-and-skip behavior, now with each violated rule named, and
  gains regression tests.
- **The snapcraft reference, the SKILL.md error table and `layout-constraints.md` are
  corrected**, including the timing note and the broken `/tmp` example.

## Capabilities

### New Capabilities

_None._

### Modified Capabilities

- `snapcraft-author`: the "Safe incremental edits" requirement states snapd's rules
  instead of the wrong example list.

## Impact

- **Skills:**
  - `snapcraft-author`: `scripts/patch_snapcraft.py`, `tests/test_patch_snapcraft.py`,
    `references/snapcraft-reference.md`, `SKILL.md`.
  - `snap-oci-analyzer`: `references/layout-constraints.md`,
    `references/analysis-checklist.md`.
- **Schemas:** none.
- **Not affected:** `snap-analyzer` (it records layouts but doesn't restate the rules),
  `snap-validator`, `snap-builder`, `snap-trimmer`, `snap-publisher`.
