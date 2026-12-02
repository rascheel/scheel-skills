## Context

snapd validates layouts in `snap/validate.go` and runs that validation during
`snap pack` (`snap/pack/pack.go`: `CheckSkeleton` calls `snap.Validate`, which calls
`ValidateLayoutAll`). This change was checked against `master` at `b7574cf`
(2026-10-15). The skills restate these rules in four places, and two of them are wrong.

## Goals / Non-Goals

**Goals:** the skills' layout rules match snapd; the patcher catches every rule it can
check from the manifest alone; one reference per skill states the rules.

**Non-Goals:**
- Checking that `$SNAP` sources exist. Only the built snap can show that, and `snap pack`
  already does it.
- Making the patcher fail hard. It keeps warn-and-skip so the valid entries still apply.
- Changing which paths the analyzers choose to lay out.

## Decisions

### 1. The rules, as snapd has them

| # | Rule | snapd source |
|---|---|---|
| 1 | Target not in or under `/dev`, `/proc`, `/sys`, `/media`, `/run`, `/var/run`, `/tmp`, `/var/lib/snapd`, `/lib/firmware`, `/usr/lib/firmware`, `/lib/modules`, `/usr/lib/modules`, `/var/snap`, `/home`, `/boot`, `/lost+found` | `layoutRejectionList` |
| 2 | Target's top-level directory is one of `bin etc lib lib64 meta mnt opt root sbin snap srv usr var writable` | `ValidateLayoutAll` |
| 3 | Target not under `/snap/<another snap>` | `ValidateLayoutAll` |
| 4 | Target not under another layout's target | `ValidateLayout` constraints |
| 5 | `bind`, `bind-file` and `symlink` sources start with `$SNAP`, `$SNAP_DATA` or `$SNAP_COMMON` | `ValidateLayout` |
| 6 | Exactly one of `bind`, `bind-file`, `symlink`, `type: tmpfs` | `ValidateLayout` |
| 7 | A `$SNAP` bind source exists in the snap as a directory (`bind`) or a file (`bind-file`) | `validateLayoutPaths` (pack time) |

### 2. One stricter rule is kept: no whole top-level directory

snapd accepts `/opt` or `/usr` as a target. Binding over one hides the base's copy, which
is never what a skill means. The patcher keeps rejecting depth-1 targets, and its message
says this is the skills' own rule, not snapd's.

### 3. The patcher checks against the existing manifest

Rule 4 needs the layouts already in `snapcraft.yaml`, so validation moves after the
manifest is loaded. A new target is rejected if it sits under an existing one, or if an
existing one sits under it. Rule 3 needs the snap name, which the patcher takes from the
manifest's `name:`.

### 4. Rule 5 matches literal prefixes

snapd expands variables before comparing. The patcher compares the literal prefix: `$SNAP`
followed by `/` or the end of the string, `$SNAP_DATA`, or `$SNAP_COMMON`. That rejects
`$SNAP_USER_DATA`, `$XDG_RUNTIME_DIR` and absolute host paths, which are the mistakes the
skills actually make.

## Risks / Trade-offs

- **snapd may change its lists.** The reference records the commit it was checked against,
  so a future check can compare.
- **Older snapd in a build environment** may not run every check at pack time. Then the
  failure shows at install or first run. The reference says so.
