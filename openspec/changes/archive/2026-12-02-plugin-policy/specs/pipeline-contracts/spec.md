## MODIFIED Requirements

### Requirement: Additive schema evolution
Schema version bumps SHALL be additive: a new version MAY only add optional fields, so earlier producers and consumers keep interoperating. Analysis versions are `1.0`, `1.1` (`oci` block), `1.2` (top-level `target_arch`), `1.3` (top-level `config_options`), `1.4` (`snap.base_reason`, `snap.target_os`, `snap.target_os_reason`, `apps[].extensions`) and `1.5` (`build.plugin_reason`); results versions are `1.0`, `1.1` and `1.2` (`config_check`). Producers SHALL write the current version (`1.5` analysis, `1.2` results) whatever fields they populate; consumers MUST accept every supported version.

#### Scenario: Consumer reads an older analysis
- **WHEN** `snapcraft-author` reads a schema `1.0` analysis
- **THEN** it packages the snap exactly as it would a `1.5` analysis that has no `oci` block, no `target_arch`, no `config_options`, no `target_os`, no extensions and no `plugin_reason`

#### Scenario: Host build from either analyzer
- **WHEN** either analyzer writes an analysis with no target architecture and no snap options
- **THEN** its `schema_version` is `"1.5"`
