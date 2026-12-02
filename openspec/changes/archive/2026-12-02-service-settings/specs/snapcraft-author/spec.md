## ADDED Requirements

### Requirement: Service settings rendered as recorded
For each app with `apps[].service`, the skill SHALL add exactly those keys and values to that app in `snapcraft.yaml`, and MUST NOT add service keys the analysis doesn't record.

#### Scenario: Restart and reload settings
- **WHEN** an app's `service` is `{"restart-condition": "on-failure", "restart-delay": "5s", "reload-command": "bin/app reload"}`
- **THEN** that app in `snapcraft.yaml` has `restart-condition: on-failure`, `restart-delay: 5s` and `reload-command: bin/app reload`, and no other service keys

#### Scenario: No service settings
- **WHEN** a service app has no `service` object
- **THEN** the app has only `command`, `daemon`, `plugs` and the other keys the analysis records, and snapd's defaults apply
