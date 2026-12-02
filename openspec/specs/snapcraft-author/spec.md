# snapcraft-author Specification

## Purpose
Turns `snap-analysis.json` into a buildable snap: writes `snap/snapcraft.yaml`, lifecycle hooks and `SNAP_PACKAGING.md`, then builds the `.snap`. In patch mode it applies fixes reported by `snap-validator` and rebuilds. It is the only skill in the pipeline that writes the manifest.

## Requirements

### Requirement: Analysis is required
The skill SHALL read the analysis from `/tmp/snap-analysis-<dirname>.json`, falling back to `./snap-analysis.json`. If neither exists it MUST stop and tell the user to run an analyzer first. It MUST take plugin, confinement, interface, hook and layout decisions from the analysis without re-inspecting the source or second-guessing them.

#### Scenario: No analysis present
- **WHEN** neither analysis path exists
- **THEN** the skill stops and tells the user to run `snap-analyzer` or `snap-oci-analyzer`

### Requirement: Initial packaging outputs
With no failing validation results, the skill SHALL write a complete `snap/snapcraft.yaml` with no placeholder comments, one `snap/hooks/<name>` script per entry in `hooks[]`, and a `SNAP_PACKAGING.md` covering prerequisites, build command, devmode and strict install, `snap connect` for every interface with `auto_connected: false`, a `snap set` example with the default for every snap option, troubleshooting, and the analysis `notes[]`. It MUST write them directly, not show drafts for approval.

#### Scenario: Manual-connect interface
- **WHEN** the analysis lists `camera` with `auto_connected: false`
- **THEN** `SNAP_PACKAGING.md` includes the exact `snap connect <snap>:camera` command

#### Scenario: No hooks in analysis
- **WHEN** `hooks[]` is empty
- **THEN** no files are created under `snap/hooks/`

#### Scenario: Source build with snap options
- **WHEN** a source analysis records `daemon.port`, `daemon.host` and `daemon.msg` in `config_options[]`
- **THEN** `SNAP_PACKAGING.md` shows a `snap set <snap>` example for each of the three keys

### Requirement: Manifest rules for source builds
For source analyses the manifest SHALL use the analysis's `snap.base`, and MUST NOT set `build-base` unless that base is `bare`. It MUST NOT set `confinement: devmode`. When `build.override_build_extra` is set, the part's `override-build` MUST run `craftctl default` before the extra commands. The skill SHALL prefer `stage-packages` and `build-packages` over `stage-snaps` and `build-snaps` so CVE reporting keeps working. Package names in `stage-packages` and `build-packages` SHALL be valid for the Ubuntu release of that base.

#### Scenario: Extra post-build steps
- **WHEN** `build.override_build_extra` is non-null
- **THEN** the part's `override-build` starts with `craftctl default` followed by those commands

#### Scenario: Default base
- **WHEN** a source analysis records `snap.base: core26`
- **THEN** the manifest has `base: core26` and no `build-base:` key

#### Scenario: Older analysis without a reason
- **WHEN** a schema `1.3` source analysis records `snap.base: core24` and no `base_reason`
- **THEN** the manifest has `base: core24`

### Requirement: Architecture pinning
When the effective target architecture is set, the manifest SHALL contain a single-entry `platforms:` stanza whose key and `build-for` equal that architecture, with `build-on: [amd64, arm64]`. When it is null, `platforms:` MUST be omitted.

#### Scenario: Host build
- **WHEN** the analysis has no `oci` block and `target_arch` is null
- **THEN** the manifest has no `platforms:` stanza

#### Scenario: Cross-architecture source build
- **WHEN** top-level `target_arch` is `riscv64`
- **THEN** `platforms:` has a single `riscv64` entry with `build-for: [riscv64]`

### Requirement: OCI rendering
When the analysis has an `oci` block, the skill SHALL refine the `docker-to-snap` scaffold manifest in place rather than starting from the blank template. It SHALL keep the scaffold's `base:` (which the analysis's `snap.base` mirrors; the scaffold wins if they differ) and `platforms:` stanza, generating `platforms:` from `oci.target_arch` only if the scaffold lacks it. It SHALL render `system-usernames`, override steps, content-interface slots and plugs, and configure/install hook bodies from the `oci.*` facts. It MUST append to the generated install hook and merge the `hooks:` stanza instead of replacing them.

#### Scenario: Scaffold already pins the architecture
- **WHEN** the scaffold's `platforms:` entry matches `oci.target_arch`
- **THEN** the stanza is kept unchanged

#### Scenario: Non-root image
- **WHEN** `oci.system_usernames.needed` is true
- **THEN** the manifest declares `system-usernames` and the app drops privileges using the recorded method

#### Scenario: Content path also has a layout
- **WHEN** a content plug's target and a layout would bind the same path
- **THEN** only the content plug is rendered

### Requirement: Source tree is never modified
The skill MUST NOT write to a container `rootfs/`. Every change the image needs SHALL be encoded as an `override-build` or `override-prime` step. glibc mismatches MUST be handled by RPATH embedding and never by adding `LD_LIBRARY_PATH`.

#### Scenario: glibc mismatch in OCI mode
- **WHEN** `oci.glibc_compat.mitigation` is `rpath_embed`
- **THEN** an `override-build` step calls the scaffold's generated `embed_rpath.sh`
- **AND** no `LD_LIBRARY_PATH` is added to any app environment

### Requirement: Patch mode
When `snap-validation-results.json` is present with `clean: false`, the skill SHALL patch the existing manifest and rebuild instead of regenerating it. Non-empty `diagnostics[]` MUST stop the skill without changing the manifest or rebuilding. Otherwise each remediation SHALL be applied by kind:
- A denial adds the suggested interface to that app's plugs, without creating duplicates.
- A denial on a hardcoded path adds a layout.
- `devmode_pass: false` is fixed at its root cause (command path, install step, interpreter or RPATH) without changing plugs or layouts.
- In OCI mode, each reproducibility diff becomes an override step.

#### Scenario: Denial suggests an existing plug
- **WHEN** a denial suggests `network` and the app already plugs `network`
- **THEN** the plug list is unchanged

#### Scenario: Devmode crash
- **WHEN** results have `devmode_pass: false` with notes pointing to a wrong command path
- **THEN** the command path is corrected and no plugs or layouts are added

#### Scenario: Validation diagnostics
- **WHEN** results contain a `missing-snap` diagnostic
- **THEN** the skill reports it and stops without editing the manifest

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

### Requirement: Isolated, traceable builds
The skill SHALL build with `snapcraft pack` and `SNAPCRAFT_BUILD_INFO=1`, retrying after fixes up to 3 attempts. It MUST NOT use `--destructive-mode`.

#### Scenario: Build keeps failing
- **WHEN** the third build attempt fails
- **THEN** the skill stops and reports the last `snapcraft pack` error

### Requirement: Chat report
After a successful build, the skill SHALL report the files created, the base and target OS, the plugin and confinement, the interfaces that need `snap connect`, and analysis notes the user should act on.

#### Scenario: Build succeeds
- **WHEN** a `.snap` is produced
- **THEN** the report lists `snap/snapcraft.yaml`, any hooks, `SNAP_PACKAGING.md` and the `.snap` file

### Requirement: Configure hook for source builds
When a source analysis records top-level `config_options[]`, the generated `configure` hook SHALL, for each option: validate the value by its type (including `true`/`false` for `boolean`) only when it is non-empty, so an unset key never fails `snap set`; and, when `restart_required` is true, restart each daemon app only if that daemon is currently active. For options with `source: "snapctl"` the hook MUST NOT write a config file, because the app reads the value itself.

#### Scenario: Option changed on a running daemon
- **WHEN** an option has `restart_required: true` and the user runs `snap set` with a valid value while the daemon is running
- **THEN** the hook accepts the value and restarts the daemon

#### Scenario: Invalid value
- **WHEN** the user sets a `boolean` option to `maybe`, or an `enum` option to a value outside `allowed_values`
- **THEN** the hook exits non-zero with a message naming the key, and `snap set` fails

#### Scenario: Hook runs at install time
- **WHEN** snapd runs the `configure` hook during installation, before any service has started
- **THEN** the hook succeeds without restarting anything

#### Scenario: App reads snapctl itself
- **WHEN** every recorded option has `source: "snapctl"`
- **THEN** the hook writes no config file

### Requirement: Install hook seeds option defaults
When a source analysis records top-level `config_options[]` and lists `install` in `hooks[]`, the install hook SHALL seed each option's non-null default with `snapctl set`, only if that key is unset.

#### Scenario: Default seeded on first install
- **WHEN** an option `log.level` has default `info` and is unset at install time
- **THEN** the install hook sets `log.level` to `info`

#### Scenario: Existing value kept
- **WHEN** the user has already set `log.level` before the install hook runs
- **THEN** the install hook leaves the value unchanged

### Requirement: Command wrappers pass arguments through
When the skill renders a wrapper script for a command app (`daemon: null`), the wrapper SHALL end by exec'ing the binary with `"$@"`, and MUST NOT hardcode a path or flag that the user would choose on each run. The skill SHALL render every app the analysis lists, with the app type the analysis records.

#### Scenario: Wrapped command app
- **WHEN** the analysis lists a command app whose command is a wrapper script
- **THEN** the generated wrapper's last command is `exec "$SNAP/<path-to-binary>" "$@"` and running `<snap> <dir>` passes `<dir>` to the binary

#### Scenario: Command and service apps
- **WHEN** the analysis lists a command app and a service app named `daemon`
- **THEN** `snapcraft.yaml` has both apps, and only `daemon` has a `daemon:` key

### Requirement: Extensions and graphics come from the analysis
The skill SHALL render exactly the extensions each app lists in `apps[].extensions`, and MUST NOT add an extension the analysis doesn't list. When `snap.target_os` is `ubuntu-core`, the manifest MUST contain no extension other than `gpu`, and a graphical app's parts, plugs, command chain and launcher SHALL follow the shared graphics reference for `snap.base`.

#### Scenario: Analysis lists no extensions
- **WHEN** a GTK app's `extensions` is absent
- **THEN** the manifest has no `extensions:` key for that app

#### Scenario: Ubuntu Core graphical app
- **WHEN** the analysis has `snap.target_os: ubuntu-core` and a graphical app
- **THEN** the app's only extension is `gpu`, its command chain runs `bin/wayland-launch`, and its plugs and parts match the shared graphics reference for its base

### Requirement: Plugin comes only from the analysis
The skill SHALL render the part with exactly `build.plugin`, and MUST NOT switch to another plugin, including during build-fix retries. When the build fails because the plugin's default build step cannot work for the project, the skill SHALL stop and report that the analysis should move the part to `nil`, quoting the failing step, instead of rewriting the part.

#### Scenario: Plugin default build fails
- **WHEN** the analysis records `plugin: go` and the go plugin's build step fails on a custom toolchain requirement
- **THEN** the manifest still uses `plugin: go`, and the report says the analysis should use `nil` and why

#### Scenario: nil build
- **WHEN** the analysis records `plugin: nil` with the build in `build.override_build_extra`
- **THEN** the part's `override-build` runs `craftctl default` followed by those commands

### Requirement: Service settings rendered as recorded
For each app with `apps[].service`, the skill SHALL add exactly those keys and values to that app in `snapcraft.yaml`, and MUST NOT add service keys the analysis doesn't record.

#### Scenario: Restart and reload settings
- **WHEN** an app's `service` is `{"restart-condition": "on-failure", "restart-delay": "5s", "reload-command": "bin/app reload"}`
- **THEN** that app in `snapcraft.yaml` has `restart-condition: on-failure`, `restart-delay: 5s` and `reload-command: bin/app reload`, and no other service keys

#### Scenario: No service settings
- **WHEN** a service app has no `service` object
- **THEN** the app has only `command`, `daemon`, `plugs` and the other keys the analysis records, and snapd's defaults apply

### Requirement: Build snaps and environment rendered as recorded
The skill SHALL render `build.build_snaps` as the part's `build-snaps:` and `build.build_environment` as its `build-environment:`, values verbatim, and MUST NOT add a toolchain or build flag the analysis doesn't list. If a build fails because one is missing, it SHALL report that the analysis should record it.

#### Scenario: Go toolchain from the analysis
- **WHEN** the analysis has `build.build_snaps: ["go/latest/stable"]`
- **THEN** the part has `build-snaps: [go/latest/stable]` and no `golang-go` build package is added

### Requirement: One patch run per denial set
When several apps need the same plug, the skill SHALL add it with one `patch_snapcraft.py` run that repeats `--app`, so the backup holds the pre-patch manifest. The patcher MUST keep the manifest's list indentation and the blank line after a patched list.

#### Scenario: Two apps miss hardware-observe
- **WHEN** `denials[]` suggests `hardware-observe` for `irqwatch` and `daemon`
- **THEN** one run with `--app irqwatch --app daemon` adds it to both, and `snapcraft.yaml.bak` equals the manifest before the run

### Requirement: Generated hooks are extended safely
In OCI mode the skill SHALL put its install-hook additions before the generated `/etc/hosts` block (which exits early when `network-control` isn't connected), SHALL keep the generated hooks' error handling, and in a devmode build-fix SHALL treat a Docker idiom that breaks under snapd (such as logging to `/dev/stdout`) as a root cause.

#### Scenario: network-control not connected at install
- **WHEN** the install hook runs without `network-control`
- **THEN** the config-seeding additions still run

### Requirement: Only fix denials are patched
In patch mode the skill SHALL add plugs only for denials whose `disposition` is `fix` or absent, and SHALL leave `expected` and `investigate` denials unchanged.

#### Scenario: Expected denial in the results
- **WHEN** the results hold a `fix` denial suggesting `network-bind` and an `expected` `setgroups` denial
- **THEN** only `network-bind` is added
