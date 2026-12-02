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
- **WHEN** the matching plugin is not listed by `snapcraft list-plugins --base <snap.base>`
- **THEN** `build.plugin` is `nil` and `build.plugin_reason` says the plugin isn't available for that base

### Requirement: Target architecture
The skill SHALL set top-level `target_arch` to `null` unless a non-host architecture is requested by the caller or the user. When one is requested, it MUST record one of the allowed architecture names. In every case `schema_version` SHALL be the current analysis version, `"1.5"`.

#### Scenario: Cross-architecture request
- **WHEN** snap-builder passes target architecture `arm64`
- **THEN** the analysis has `target_arch: "arm64"` and `schema_version: "1.5"`

#### Scenario: No architecture requested
- **WHEN** no target architecture is given
- **THEN** the analysis has `target_arch: null` and `schema_version: "1.5"`
