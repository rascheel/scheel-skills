# snap-analyzer Specification

## Purpose
Scans an application's source code and produces `snap-analysis.json`, the packaging specification that `snapcraft-author` turns into a snap. It records facts and decisions only and never writes snap artifacts.

## Requirements

### Requirement: Analysis output only
The skill SHALL write exactly one output, the analysis file at `/tmp/snap-analysis-<dirname>.json`, and MUST NOT generate `snapcraft.yaml`, hooks, or any other snap artifact.

#### Scenario: Analysis completes
- **WHEN** the analyzer finishes on a source project
- **THEN** the analysis file exists at the `/tmp` path and validates against `schema/snap-analysis.schema.json`
- **AND** no `snap/` directory or `snapcraft.yaml` has been created or modified

### Requirement: Evidence from the repository
The skill SHALL derive language, build system, entry points, app type, resource usage, hardcoded paths and version from files in the repository. It MUST NOT ask the user for information that can be read from the repository.

#### Scenario: Version is in a manifest file
- **WHEN** the project's version is declared in `go.mod`, `package.json`, `setup.py`, `CMakeLists.txt`, a `VERSION` file or a git tag
- **THEN** `project.version` is taken from it without asking the user

### Requirement: Strict confinement by default
The skill SHALL record `snap.confinement: strict` unless the app cannot work within snap interfaces. Before recording `classic`, it MUST ask the user and warn that classic snaps need manual Snap Store approval (typically 3–5 business days, not guaranteed) and do not run on Ubuntu Core.

#### Scenario: App fits strict confinement
- **WHEN** the app's needs can be met by snap interfaces
- **THEN** the analysis records `confinement: strict` without asking the user

#### Scenario: User confirms classic
- **WHEN** classic appears necessary and the user explicitly confirms it after the warning
- **THEN** the analysis records `confinement: classic`, a `classic_reason`, and both caveats in `notes[]`

#### Scenario: User declines classic
- **WHEN** classic appears necessary but the user chooses strict
- **THEN** the analysis records `confinement: strict` and maps interfaces to cover the app's needs

### Requirement: Plugin selection
The skill SHALL record the snapcraft language plugin for the project's build system in `build.plugin` when the project builds the ecosystem's standard way and the plugin's default build step can be kept, with any extra steps after it recorded in `build.override_build_extra`. It SHALL record `nil`, with the whole build in `build.override_build_extra`, when the recipe would have to replace the plugin's build step, or override its toolchain or install layout, or when the plugin is not available for `snap.base`. It SHALL record `dump` only for prebuilt artifacts. In every case it SHALL record in `build.plugin_reason` the plugin chosen and the fact that decided it.

#### Scenario: Go module project
- **WHEN** the project root contains `go.mod` and builds with a plain `go build`
- **THEN** `build.plugin` is `go` and `build.plugin_reason` says the module layout is standard

#### Scenario: Extra steps after a standard build
- **WHEN** a Rust project builds with plain `cargo build` but also needs shell completions generated afterwards
- **THEN** `build.plugin` is `rust` and the completion steps are in `build.override_build_extra`

#### Scenario: Build that would replace the plugin's step
- **WHEN** a Go project builds through a Makefile that downloads a pinned toolchain and runs custom `go build` flags the plugin can't express
- **THEN** `build.plugin` is `nil`, `build.override_build_extra` holds the full build, and `build.plugin_reason` names the toolchain as the reason

#### Scenario: Plugin missing for the base
- **WHEN** the matching plugin is not listed by `snapcraft plugins --base <snap.base>`
- **THEN** `build.plugin` is `nil` and `build.plugin_reason` says the plugin isn't available for that base

### Requirement: Interface mapping
For every system resource the app uses, the skill SHALL record an interface in `interfaces[]` with the apps that need it, whether it auto-connects, and a one-sentence reason. `apps[].plugs` MUST list interface names only.

#### Scenario: Network server
- **WHEN** the app listens on a network socket
- **THEN** `interfaces[]` contains `network-bind` with `auto_connected: true` and a reason, and the listening app's `plugs` includes `network-bind`

### Requirement: Hooks and layouts only when needed
The skill SHALL list a hook in `hooks[]` only for a real lifecycle need (first-run setup, snap options, interface connect/disconnect, or refresh migration), and SHALL add `layouts` entries only for paths the app hardcodes outside snap-writable locations. Recording any snap option is a need that MUST add `configure`, because snapd rejects `snap set` on a snap without that hook. With no need, `hooks` MUST be `[]`.

#### Scenario: Stateless CLI tool
- **WHEN** the app is a CLI with no setup, config or migration needs
- **THEN** `hooks` is `[]`

#### Scenario: Options recorded
- **WHEN** the analysis records snap options
- **THEN** `hooks[]` contains `configure`, and the analysis passes `schema/validate_contracts.py`

### Requirement: Target architecture
The skill SHALL set top-level `target_arch` to `null` unless a non-host architecture is requested by the caller or the user. When one is requested, it MUST record one of the allowed architecture names. In every case `schema_version` SHALL be the current analysis version, `"1.6"`.

#### Scenario: Cross-architecture request
- **WHEN** snap-builder passes target architecture `arm64`
- **THEN** the analysis has `target_arch: "arm64"` and `schema_version: "1.6"`

#### Scenario: No architecture requested
- **WHEN** no target architecture is given
- **THEN** the analysis has `target_arch: null` and `schema_version: "1.6"`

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

### Requirement: Snap options are recorded
When the app's code, wrapper or planned hooks read a snap option with `snapctl get`, or the analysis plans to seed one with `snapctl set`, the skill SHALL record each option once in top-level `config_options[]` with its key, `source: "snapctl"`, a type, its default (or `null`), and `restart_required`, which is true when a running daemon reads the option only at startup. It MUST then list `configure` in `hooks[]`, and SHALL list `install` when any recorded option has a non-null default to seed.

#### Scenario: Daemon reads options at startup
- **WHEN** a daemon script reads `daemon.port`, `daemon.host` and `daemon.msg` with `snapctl get` once at startup and needs defaults
- **THEN** `config_options[]` lists all three keys with `source: "snapctl"`, their defaults and `restart_required: true`
- **AND** `hooks[]` contains both `install` and `configure`

#### Scenario: On/off flag
- **WHEN** the app reads a `debug` option with `snapctl get` and only accepts `true` or `false`
- **THEN** the option is recorded with type `boolean`, not `string`

#### Scenario: App has no snap options
- **WHEN** nothing in the repository calls `snapctl get` and no option seeding is planned
- **THEN** `config_options` is absent or `[]` and `configure` is not listed for that reason

### Requirement: App type follows upstream usage
The skill SHALL decide each app's type from how upstream expects it to be run, and record that usage in `notes[]`. When each run takes arguments the user chooses, it SHALL ship a command app (`daemon: null`) whose command passes arguments through. It MUST add a service app only for a real signal: a bundled unit or init script, a documented service mode, a fixed startup config, or start-on-boot docs. A service-only snap MUST record why in `notes[]`.

#### Scenario: Server run on a chosen directory
- **WHEN** upstream's usage is `tool <path> [flags]` in the foreground and the repository has no unit file or service mode (for example darkhttpd or dufs)
- **THEN** `apps[]` has a command app with `daemon: null` whose command passes arguments through, no service app, and `notes[]` records the usage

#### Scenario: Command with a service mode
- **WHEN** upstream ships a user-facing command and a documented service mode such as `ollama serve`
- **THEN** `apps[]` has a command app named after the binary and a service app named `daemon`

#### Scenario: Pure service
- **WHEN** upstream is a foreground service that takes no arguments and reads only snap options (for example simple-server)
- **THEN** a service-only `apps[]` is allowed, and `notes[]` records why there is no command app

### Requirement: Plugs and options match the app type
The skill SHALL declare `home` or `removable-media` only for an app whose command can reach user-chosen paths. It MUST NOT record a snap option that nothing reads: an option needs the upstream code, or the wrapper of a service app justified under "App type follows upstream usage", to read it, and the reason SHALL be recorded in `notes[]`.

#### Scenario: Fixed-root service
- **WHEN** a service app serves only a fixed directory under `$SNAP_COMMON`
- **THEN** that app's `plugs` contain neither `home` nor `removable-media`

#### Scenario: Plain command
- **WHEN** the snap has only command apps and upstream never calls `snapctl`
- **THEN** `config_options` is absent or `[]`, and no `configure` hook is listed for snap options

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

### Requirement: Service settings follow upstream
For each service app, the skill SHALL record in `apps[].service` the snapcraft service keys that an upstream systemd unit, timer, socket or documented behavior states, using the mapping in its checklist, and SHALL name the source in `notes[]`. It MUST NOT record a key upstream doesn't state, and MUST NOT set `apps[].service` on a command app. Durations SHALL be converted to snapd's format (`ns`, `us`, `ms`, `s`, `m`; no hours).

#### Scenario: Unit with restart and stop settings
- **WHEN** the bundled unit has `Restart=on-failure`, `RestartSec=5`, `TimeoutStopSec=1h` and `ExecReload=/usr/bin/app reload`
- **THEN** that app's `service` is `{"restart-condition": "on-failure", "restart-delay": "5s", "stop-timeout": "60m", "reload-command": "bin/app reload"}`

#### Scenario: No unit file
- **WHEN** a service app has no upstream unit and no documented service behavior
- **THEN** its `service` is absent

#### Scenario: Timer unit
- **WHEN** upstream ships `backup.timer` with `OnCalendar=daily` for a oneshot `backup.service`
- **THEN** the backup app has `daemon: "oneshot"` and `service.timer` set to a daily snapd timer, and `notes[]` names `backup.timer`

### Requirement: Licenses of compiled-in dependencies ship with the snap
When the app compiles or bundles its dependencies into its own files (Go or Rust binaries, a bundled JavaScript build with no `node_modules` shipped), the skill SHALL append to `build.override_build_extra` a step that writes those dependencies' licenses under `$CRAFT_PART_INSTALL/usr/share/doc/<snap-name>/`, and SHALL say so in `notes[]`. It MUST NOT add the step when the dependencies ship as separate files carrying their own licenses.

#### Scenario: Go module
- **WHEN** the project is a Go module built with the go plugin
- **THEN** `build.override_build_extra` contains a `go-licenses save` step writing under `usr/share/doc/<snap-name>/`

#### Scenario: Python package
- **WHEN** the project is a Python package installed into site-packages
- **THEN** no dependency-license step is added

### Requirement: Slot providers on Ubuntu Core are named
When `snap.target_os` is `ubuntu-core`, the skill SHALL add a `notes[]` entry for every plugged interface whose slot snapd does not provide on Ubuntu Core (such as `audio-playback`, `bluez`, `network-manager`, `cups` or `wayland`), naming the snap that must provide it, and MUST NOT plug `x11` or `desktop` for an Ubuntu Core target.

#### Scenario: Audio on an Ubuntu Core device
- **WHEN** an `ubuntu-core` app plugs `audio-playback`
- **THEN** `notes[]` says a sound-server snap must provide the slot and be in the model

### Requirement: Toolchain and build flags are recorded
When the chosen plugin doesn't install its own toolchain (`go`, `meson`, `dotnet`, `maven`, `gradle`, and `npm` without `npm-include-node`), the skill SHALL record it in `build.build_snaps` or `build.build_packages`. When upstream's build passes flags the plugin's default build doesn't, the skill SHALL record them in `build.build_environment`, referencing `$SNAPCRAFT_PROJECT_VERSION` instead of repeating the version.

#### Scenario: Go module
- **WHEN** `build.plugin` is `go`
- **THEN** `build.build_snaps` contains `go/latest/stable` or a pinned `go/<x.y>/stable` track

#### Scenario: Version stamped by the Makefile
- **WHEN** the Makefile builds with `-ldflags "-X main.version=$(VERSION)"`
- **THEN** `build.build_environment` has `GOFLAGS` set to `-ldflags=-X=main.version=$SNAPCRAFT_PROJECT_VERSION`

#### Scenario: Project's own license with go-licenses
- **WHEN** the Go license step runs
- **THEN** it ships the project's own license file directly, skips the project's module with `--ignore`, and uses a pinned go-licenses version
