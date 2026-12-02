## ADDED Requirements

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
