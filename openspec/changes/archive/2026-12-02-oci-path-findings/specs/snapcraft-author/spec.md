## ADDED Requirements

### Requirement: Generated hooks are extended safely
In OCI mode the skill SHALL put its install-hook additions before the generated `/etc/hosts` block (which exits early when `network-control` isn't connected), SHALL keep the generated hooks' error handling, and in a devmode build-fix SHALL treat a Docker idiom that breaks under snapd (such as logging to `/dev/stdout`) as a root cause.

#### Scenario: network-control not connected at install
- **WHEN** the install hook runs without `network-control`
- **THEN** the config-seeding additions still run
