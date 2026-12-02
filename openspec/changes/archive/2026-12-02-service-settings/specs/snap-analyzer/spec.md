## ADDED Requirements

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

## MODIFIED Requirements

### Requirement: Target architecture
The skill SHALL set top-level `target_arch` to `null` unless a non-host architecture is requested by the caller or the user. When one is requested, it MUST record one of the allowed architecture names. In every case `schema_version` SHALL be the current analysis version, `"1.6"`.

#### Scenario: Cross-architecture request
- **WHEN** snap-builder passes target architecture `arm64`
- **THEN** the analysis has `target_arch: "arm64"` and `schema_version: "1.6"`

#### Scenario: No architecture requested
- **WHEN** no target architecture is given
- **THEN** the analysis has `target_arch: null` and `schema_version: "1.6"`
