## ADDED Requirements

### Requirement: Service settings are snapcraft's keys, on service apps only
`apps[].service` SHALL contain only snapcraft's app service keys (`install-mode`, `refresh-mode`, `restart-condition`, `restart-delay`, `stop-mode`, `stop-timeout`, `start-timeout`, `watchdog-timeout`, `success-exit-status`, `stop-command`, `reload-command`, `post-stop-command`, `timer`, `before`, `after`, `sockets`, `activates-on`, `bus-name`), with the values snapcraft's schema allows, and MAY appear only on an app whose `daemon` is set. `schema/snap-analysis.schema.json` SHALL express these rules, and `schema/validate_contracts.py` MUST enforce them with or without the `jsonschema` library.

#### Scenario: Unknown key
- **WHEN** an app's `service` contains `kill-signal`
- **THEN** `schema/validate_contracts.py` rejects the analysis with exit code `1`

#### Scenario: Hours in a duration
- **WHEN** an app's `service.stop-timeout` is `1h`
- **THEN** `schema/validate_contracts.py` rejects the analysis with exit code `1`

#### Scenario: Service settings on a command app
- **WHEN** an app with `daemon: null` has a `service` object
- **THEN** `schema/validate_contracts.py` rejects the analysis with exit code `1`

## MODIFIED Requirements

### Requirement: Additive schema evolution
Schema version bumps SHALL be additive: a new version MAY only add optional fields, so earlier producers and consumers keep interoperating. Analysis versions are `1.0`, `1.1` (`oci` block), `1.2` (top-level `target_arch`), `1.3` (top-level `config_options`), `1.4` (`snap.base_reason`, `snap.target_os`, `snap.target_os_reason`, `apps[].extensions`), `1.5` (`build.plugin_reason`) and `1.6` (`apps[].service`); results versions are `1.0`, `1.1` and `1.2` (`config_check`). Producers SHALL write the current version (`1.6` analysis, `1.2` results) whatever fields they populate; consumers MUST accept every supported version.

#### Scenario: Consumer reads an older analysis
- **WHEN** `snapcraft-author` reads a schema `1.0` analysis
- **THEN** it packages the snap exactly as it would a `1.6` analysis that has no `oci` block, no `target_arch`, no `config_options`, no `target_os`, no extensions no `plugin_reason` and no service settings

#### Scenario: Host build from either analyzer
- **WHEN** either analyzer writes an analysis with no target architecture and no snap options
- **THEN** its `schema_version` is `"1.6"`

