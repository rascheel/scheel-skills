## ADDED Requirements

### Requirement: Devmode crashes are unclean without a diagnostic
When the devmode check fails, the skill SHALL write `devmode_pass: false`, `clean: false`, `denials: []` and no diagnostic for the crash, so that snap-builder routes it to the build-fix branch. For daemons, the devmode check SHALL confirm each service is still active after startup and, where it serves a port, that it responds.

#### Scenario: Daemon crash-loops in devmode
- **WHEN** the service restarts until systemd gives up
- **THEN** results have `devmode_pass: false`, `clean: false`, an empty `diagnostics[]`, and the evidence in `devmode_notes[]`

### Requirement: The test container's own logging is silenced
Before running the snap, the skill SHALL mask the container's `rsyslog.service` and `syslog.socket`, whose denials otherwise exhaust the kernel's audit rate limit. If every run of an app still had suppressed messages, it SHALL record a `denial-check-incomplete` diagnostic.

#### Scenario: Fresh ubuntu:24.04 container
- **WHEN** the container has booted
- **THEN** rsyslog and its socket are masked before the snap is installed

### Requirement: Reproducibility check is isolated and complete
The reproducibility check SHALL re-extract into a new absolute folder outside the project (docker-to-snap clears its output folder), SHALL compare with `diff -rq --no-dereference`, and SHALL compare permissions, owners and symlink targets separately.

#### Scenario: Image with absolute symlinks
- **WHEN** the image contains absolute symlinks that dangle outside it
- **THEN** they are compared as links and not reported as errors or differences
