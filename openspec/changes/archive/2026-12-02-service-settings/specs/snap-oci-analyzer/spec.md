## MODIFIED Requirements

### Requirement: OCI analysis shape
The analysis SHALL have `schema_version: "1.6"`, `snap.base` equal to the `docker-to-snap` scaffold's `base:` with `snap.base_reason` naming the scaffold, `snap.target_os` taken from snap-builder (or `ubuntu` when none is passed) with its reason, `snap.confinement: strict`, and `build.plugin: dump` with a local `rootfs/` source and a `build.plugin_reason` naming the extracted rootfs. Snap options SHALL go only in `oci.config_options[]`. `oci.reproducibility_baseline` MUST always hold the tarball path and exact extraction command. Classic confinement MUST NOT be chosen unless the user insists, and then only via `snap-analyzer`'s classic warning flow. When `snap.target_os` is `ubuntu-core`, no app SHALL list an extension other than `gpu`. When the image config sets `StopSignal` to a signal snapd supports (`SIGTERM`, `SIGHUP`, `SIGUSR1`, `SIGUSR2`, `SIGINT`), the service app's `service.stop-mode` SHALL be the matching lower-case value (for example `sigint`).

#### Scenario: Scaffold uses core26
- **WHEN** the `docker-to-snap` scaffold declares `base: core26`
- **THEN** the analysis records `snap.base: core26` and `snap.base_reason` names the scaffold

#### Scenario: Analysis written after a tarball extraction
- **WHEN** the image was extracted from a tarball
- **THEN** `oci.reproducibility_baseline` records that tarball path and the exact `docker-to-snap` command used

#### Scenario: Current schema version
- **WHEN** the analysis is written
- **THEN** its `schema_version` is `"1.6"`, it has no top-level `config_options`, and `build.plugin_reason` is set

#### Scenario: Image for an Ubuntu Core device
- **WHEN** snap-builder passes target OS `ubuntu-core`
- **THEN** the analysis records `snap.target_os: ubuntu-core` and keeps the scaffold's base

#### Scenario: Image sets a stop signal
- **WHEN** the image config has `StopSignal: SIGQUIT` for a service entrypoint
- **THEN** `service.stop-mode` is not set, because snapd has no `sigquit` mode, and `notes[]` says the signal was dropped
