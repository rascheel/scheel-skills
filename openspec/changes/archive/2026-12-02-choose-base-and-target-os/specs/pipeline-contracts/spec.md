## ADDED Requirements

### Requirement: Ubuntu Core targets are strict and use no desktop extensions
An analysis with `snap.target_os: ubuntu-core` MUST have `snap.confinement: strict`, and no entry in `apps[]` may list an extension other than `gpu`, the extension the `canonical/iot-example-graphical-snap` pattern uses to provide the GPU libraries. An analysis without `snap.target_os` SHALL be treated as `ubuntu`. `schema/snap-analysis.schema.json` SHALL express both rules, and `schema/validate_contracts.py` MUST enforce them with or without the `jsonschema` library.

#### Scenario: Classic snap for Ubuntu Core
- **WHEN** an analysis has `snap.target_os: ubuntu-core` and `snap.confinement: classic`
- **THEN** `schema/validate_contracts.py` rejects it with exit code `1`, with or without the `jsonschema` library

#### Scenario: Desktop extension on Ubuntu Core
- **WHEN** an analysis has `snap.target_os: ubuntu-core` and an app with `extensions: ["gpu", "gnome"]`
- **THEN** `schema/validate_contracts.py` rejects it with exit code `1`

#### Scenario: gpu extension on Ubuntu Core
- **WHEN** an analysis has `snap.target_os: ubuntu-core` and a graphical app with `extensions: ["gpu"]`
- **THEN** it validates

#### Scenario: Older analysis without a target
- **WHEN** a schema `1.3` analysis has no `snap.target_os`
- **THEN** it validates, and consumers treat it as `ubuntu`

## MODIFIED Requirements

### Requirement: Additive schema evolution
Schema version bumps SHALL be additive: a new version MAY only add optional fields, so earlier producers and consumers keep interoperating. Analysis versions are `1.0`, `1.1` (`oci` block), `1.2` (top-level `target_arch`), `1.3` (top-level `config_options`) and `1.4` (`snap.base_reason`, `snap.target_os`, `snap.target_os_reason`, `apps[].extensions`); results versions are `1.0`, `1.1` and `1.2` (`config_check`). Producers SHALL write the current version (`1.4` analysis, `1.2` results) whatever fields they populate; consumers MUST accept every supported version.

#### Scenario: Consumer reads an older analysis
- **WHEN** `snapcraft-author` reads a schema `1.0` analysis
- **THEN** it packages the snap exactly as it would a `1.4` analysis that has no `oci` block, no `target_arch`, no `config_options`, no `target_os` and no extensions

#### Scenario: Host build from either analyzer
- **WHEN** either analyzer writes an analysis with no target architecture and no snap options
- **THEN** its `schema_version` is `"1.4"`
