## ADDED Requirements

### Requirement: Base selection
The skill SHALL choose `snap.base` from the first source that applies: the `base:` of an existing `snapcraft.yaml` in the project; the Ubuntu release the project targets, from evidence such as CI runner images, Dockerfile `FROM ubuntu:` lines or a minimum library version; or `core26`. It SHALL record the source in `snap.base_reason`. When snap-builder passes a base the user chose, that base SHALL be used and the reason SHALL say so. It MUST NOT set `build-base` unless the base is `bare`.

#### Scenario: Existing manifest
- **WHEN** the project already has `snap/snapcraft.yaml` with `base: core24`
- **THEN** the analysis records `snap.base: core24` and `snap.base_reason` names the existing manifest

#### Scenario: CI targets an Ubuntu release
- **WHEN** the project has no manifest and its CI runs on `ubuntu-24.04`
- **THEN** the analysis records `snap.base: core24` and `snap.base_reason` names the CI image

#### Scenario: No evidence
- **WHEN** nothing in the repository points to an Ubuntu release
- **THEN** the analysis records `snap.base: core26` and `snap.base_reason` says it is the default

#### Scenario: User override
- **WHEN** snap-builder passes base `core24` chosen by the user
- **THEN** the analysis records `snap.base: core24` whatever the repository suggests, and `snap.base_reason` says the user chose it

### Requirement: Target OS selection
The skill SHALL record `snap.target_os` as `ubuntu-core` or `ubuntu`, with its evidence in `snap.target_os_reason`. It SHALL use the target snap-builder passes when there is one. Otherwise it SHALL record `ubuntu-core` only for a signal in the repository: gadget or model assertions, Ubuntu Frame in the docs or config, or a graphical app that upstream runs as a full-screen service. In every other case it SHALL record `ubuntu`.

#### Scenario: Kiosk app
- **WHEN** upstream documents running the app full screen under Ubuntu Frame
- **THEN** the analysis records `snap.target_os: ubuntu-core` and `snap.target_os_reason` names that documentation

#### Scenario: Ordinary desktop app
- **WHEN** the repository has no Ubuntu Core signal and snap-builder passes no target
- **THEN** the analysis records `snap.target_os: ubuntu`

### Requirement: Extensions follow the target OS
The skill SHALL record the extensions each app uses in `apps[].extensions`. When `snap.target_os` is `ubuntu-core`, no app MAY list an extension other than `gpu`, and toolkit libraries SHALL be staged instead. When it is `ubuntu`, a graphical app SHALL list an extension that matches its toolkit and `snap.base` when one exists, and the skill SHALL otherwise stage the libraries and record in `notes[]` that no matching extension exists.

#### Scenario: GTK app on regular Ubuntu
- **WHEN** a GTK app targets `ubuntu` with a base that has a matching `gnome` extension
- **THEN** that app's `extensions` contains `gnome`

#### Scenario: GTK app on Ubuntu Core
- **WHEN** the same app targets `ubuntu-core`
- **THEN** no app lists `gnome` or any extension other than `gpu`, and the analysis records the libraries to stage

### Requirement: Graphics on Ubuntu Core
When `snap.target_os` is `ubuntu-core` and an app draws to a display, the skill SHALL record the plugs, content snap and app setup that `canonical/iot-example-graphical-snap` uses for `snap.base`, as summarised in the shared graphics reference, and SHALL record in `notes[]` which example it followed. It MUST NOT map GPU use to the `opengl` plug alone for such an app.

#### Scenario: Wayland kiosk on Ubuntu Core
- **WHEN** a graphical app targets `ubuntu-core` on `core26`
- **THEN** it lists `extensions: ["gpu"]` and plugs `opengl` and `wayland`, the analysis has a command app and a service app named `daemon`, and `notes[]` names the example branch followed

## MODIFIED Requirements

### Requirement: Target architecture
The skill SHALL set top-level `target_arch` to `null` unless a non-host architecture is requested by the caller or the user. When one is requested, it MUST record one of the allowed architecture names. In every case `schema_version` SHALL be the current analysis version, `"1.4"`.

#### Scenario: Cross-architecture request
- **WHEN** snap-builder passes target architecture `arm64`
- **THEN** the analysis has `target_arch: "arm64"` and `schema_version: "1.4"`

#### Scenario: No architecture requested
- **WHEN** no target architecture is given
- **THEN** the analysis has `target_arch: null` and `schema_version: "1.4"`

### Requirement: Chat report
After writing the analysis, the skill SHALL report its full `/tmp` path along with the chosen base and target OS with their reasons, plugin, confinement, extensions, interfaces (split into auto-connected and manual), hooks, snap options, layouts, and any assumptions recorded in `notes[]`.

#### Scenario: Manual-connect interface present
- **WHEN** the analysis includes an interface with `auto_connected: false`
- **THEN** the report names it as needing `snap connect`

#### Scenario: Snap options recorded
- **WHEN** the analysis records snap options
- **THEN** the report lists each key with its default

#### Scenario: Default base
- **WHEN** the analysis records `snap.base: core26` because there was no evidence
- **THEN** the report says the base is the default and not detected
