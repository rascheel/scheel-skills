## MODIFIED Requirements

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

## ADDED Requirements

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
