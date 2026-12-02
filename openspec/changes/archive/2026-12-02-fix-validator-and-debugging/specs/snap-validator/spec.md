## MODIFIED Requirements

### Requirement: Devmode crash check first
For every snap, the skill SHALL install and start it in devmode before the strict scan. If the snap crashes on start, it MUST set `devmode_pass: false`, record the evidence in `devmode_notes[]`, write results with `denials: []`, and stop before the strict scan without suggesting plugs or layouts. Otherwise it SHALL set `devmode_pass: true`.

#### Scenario: Binary exits immediately with no output
- **WHEN** the entrypoint exits silently in devmode
- **THEN** `devmode_pass` is false, `devmode_notes[]` quotes the evidence, and no strict scan runs

#### Scenario: Binary's interpreter is missing
- **WHEN** starting the entrypoint in devmode fails with "No such file or directory" although the binary exists
- **THEN** `devmode_pass` is false, `devmode_notes[]` quotes the evidence, and no strict scan runs

### Requirement: Strict-mode denial capture
Before the strict scan, the skill SHALL reinstall the snap without `--devmode`, confirm that `snap debug confinement` reports `strict`, and connect every declared plug that isn't connected. A plug that can't connect MUST be listed in the summary. If confinement isn't `strict`, the skill MUST record a `confinement-not-enforced` diagnostic and stop. The skill SHALL then run every CLI app and start every daemon declared in the manifest, and record each AppArmor or seccomp denial logged since the app started, with its app, suggested interface and raw log line. Denials MUST be deduplicated per (app, interface) pair. When no interface is suggested by the tooling, the skill SHALL map the denial using its denial-to-interface reference. `clean` MUST be true only when no denials were captured and `diagnostics[]` is empty.

#### Scenario: Repeated denial
- **WHEN** the same app triggers the same `network-bind` denial three times
- **THEN** `denials[]` contains one entry for that app and interface

#### Scenario: No denials
- **WHEN** all apps and daemons run without denials and no diagnostic is recorded
- **THEN** results have `clean: true` and `denials: []`

#### Scenario: Declared manual-connect plug
- **WHEN** the manifest declares `hardware-observe` (manual-connect) and the app uses it
- **THEN** the plug is connected before the scan and no denial is recorded for it

#### Scenario: Seccomp denial
- **WHEN** an app's syscall is blocked and logged as `audit: type=1326`
- **THEN** the denial is recorded with that app

#### Scenario: Container can't enforce confinement
- **WHEN** `snap debug confinement` prints `partial`
- **THEN** results carry a `confinement-not-enforced` diagnostic, `clean` is false, and no strict scan runs
