## MODIFIED Requirements

### Requirement: Service settings are snapcraft's keys, on service apps only
`apps[].service` SHALL contain only snapcraft's app service keys (`install-mode`, `refresh-mode`, `restart-condition`, `restart-delay`, `stop-mode`, `stop-timeout`, `start-timeout`, `watchdog-timeout`, `success-exit-status`, `stop-command`, `reload-command`, `post-stop-command`, `timer`, `before`, `after`, `sockets`, `activates-on`, `bus-name`, `daemon-scope`), with the values snapcraft's schema allows, and MAY appear only on an app whose `daemon` is set. `schema/snap-analysis.schema.json` SHALL express these rules, and `schema/validate_contracts.py` MUST enforce them with or without the `jsonschema` library.

#### Scenario: Unknown key
- **WHEN** an app's `service` contains `kill-signal`
- **THEN** `schema/validate_contracts.py` rejects the analysis with exit code `1`

#### Scenario: Hours in a duration
- **WHEN** an app's `service.stop-timeout` is `1h`
- **THEN** `schema/validate_contracts.py` rejects the analysis with exit code `1`

#### Scenario: Service settings on a command app
- **WHEN** an app with `daemon: null` has a `service` object
- **THEN** `schema/validate_contracts.py` rejects the analysis with exit code `1`
