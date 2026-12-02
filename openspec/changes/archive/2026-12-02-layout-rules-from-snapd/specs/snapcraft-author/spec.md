## MODIFIED Requirements

### Requirement: Safe incremental edits
Incremental changes to app plugs, layouts and part override steps SHALL go through `patch_snapcraft.py`. The script is idempotent, supports a dry run, and backs up the manifest to `snapcraft.yaml.bak` before saving. It SHALL skip, with a warning naming the rule, every layout snapd would reject: a target in or under `/dev`, `/proc`, `/sys`, `/media`, `/run`, `/var/run`, `/tmp`, `/var/lib/snapd`, `/lib/firmware`, `/usr/lib/firmware`, `/lib/modules`, `/usr/lib/modules`, `/var/snap`, `/home`, `/boot` or `/lost+found`; a target whose top-level directory is not one of `bin`, `etc`, `lib`, `lib64`, `meta`, `mnt`, `opt`, `root`, `sbin`, `snap`, `srv`, `usr`, `var` or `writable`; a target under another snap's `/snap/<name>`; a target nested with a layout already in the manifest; and a bind source that does not start with `$SNAP`, `$SNAP_DATA` or `$SNAP_COMMON`. It SHALL also skip a target that is a whole top-level directory. It MUST NOT reject targets that snapd accepts, such as paths under `/usr/lib`, `/usr/bin`, `/lib`, `/bin` or `/etc`.

#### Scenario: Reapplying the same patch
- **WHEN** the same plug, layout and override command are applied twice
- **THEN** the manifest after the second run equals the manifest after the first

#### Scenario: Library directory under /usr/lib
- **WHEN** a layout for `/usr/lib/x86_64-linux-gnu/gtk-3.0` bound to `$SNAP/usr/lib/x86_64-linux-gnu/gtk-3.0` is applied
- **THEN** it is added to the manifest

#### Scenario: New top-level directory below depth 1
- **WHEN** a layout for `/nix/store` is applied
- **THEN** it is skipped with a warning that `/nix` is not a top-level directory snapd allows

#### Scenario: Bind source outside the snap's areas
- **WHEN** a layout for `/var/lib/myapp` bound to `$XDG_RUNTIME_DIR/myapp` is applied
- **THEN** it is skipped with a warning that the source must start with `$SNAP`, `$SNAP_DATA` or `$SNAP_COMMON`

#### Scenario: Nested under an existing layout
- **WHEN** the manifest already lays out `/usr/share/myapp` and a layout for `/usr/share/myapp/data` is applied
- **THEN** the new layout is skipped with a warning naming the existing one
