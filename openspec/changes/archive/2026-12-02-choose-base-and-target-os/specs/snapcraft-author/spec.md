## ADDED Requirements

### Requirement: Extensions and graphics come from the analysis
The skill SHALL render exactly the extensions each app lists in `apps[].extensions`, and MUST NOT add an extension the analysis doesn't list. When `snap.target_os` is `ubuntu-core`, the manifest MUST contain no extension other than `gpu`, and a graphical app's parts, plugs, command chain and launcher SHALL follow the shared graphics reference for `snap.base`.

#### Scenario: Analysis lists no extensions
- **WHEN** a GTK app's `extensions` is absent
- **THEN** the manifest has no `extensions:` key for that app

#### Scenario: Ubuntu Core graphical app
- **WHEN** the analysis has `snap.target_os: ubuntu-core` and a graphical app
- **THEN** the app's only extension is `gpu`, its command chain runs `bin/wayland-launch`, and its plugs and parts match the shared graphics reference for its base

## MODIFIED Requirements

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

### Requirement: Chat report
After a successful build, the skill SHALL report the files created, the base and target OS, the plugin and confinement, the interfaces that need `snap connect`, and analysis notes the user should act on.

#### Scenario: Build succeeds
- **WHEN** a `.snap` is produced
- **THEN** the report lists `snap/snapcraft.yaml`, any hooks, `SNAP_PACKAGING.md` and the `.snap` file
