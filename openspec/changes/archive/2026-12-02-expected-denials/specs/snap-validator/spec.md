## MODIFIED Requirements

### Requirement: Strict-mode denial capture
Before the strict scan, the skill SHALL reinstall the snap without `--devmode`, confirm that `snap debug confinement` reports `strict`, and connect every declared plug that isn't connected. A plug that can't connect MUST be listed in the summary. If confinement isn't `strict`, the skill MUST record a `confinement-not-enforced` diagnostic and stop. The skill SHALL then run every CLI app and start every daemon declared in the manifest, and record each AppArmor or seccomp denial logged since the app started, read from the LXD host's kernel log (the container's journal never receives them) and filtered to the test container and the snap's profiles, with its app, suggested interface, raw log line, a `disposition` and, unless it is `fix`, a `reason`. A denial is `fix` when the app needed the access and an interface allows it, `expected` when the app's behaviour checks for that run passed, and `investigate` when the app misbehaves with no interface indicated; the skill MUST NOT mark a denial `expected` unless that app's checks passed. Denials MUST be deduplicated per (app, interface) pair, or per (app, operation) when no interface applies. When no interface is suggested by the tooling, the skill SHALL map the denial using its denial-to-interface reference. `clean` MUST be true only when every denial is `expected` and `diagnostics[]` is empty. If the host's kernel log can't be read, the skill MUST record a `denial-log-unreadable` diagnostic and stop. A run during which the kernel reports suppressed audit messages MUST be repeated and MUST NOT count as clean, unless every denial visible in it is a kind already recorded as `expected` for that app.

#### Scenario: Repeated denial
- **WHEN** the same app triggers the same `network-bind` denial three times
- **THEN** `denials[]` contains one entry for that app and interface

#### Scenario: No denials
- **WHEN** all apps and daemons run without denials and no diagnostic is recorded
- **THEN** results have `clean: true` and `denials: []`

#### Scenario: Harmless denial
- **WHEN** nginx's workers log a seccomp `setgroups` denial but run as `_daemon_` and every request succeeds
- **THEN** the denial is recorded as `expected` with that evidence as its reason, no interface is suggested, and `clean` is true

#### Scenario: Declared manual-connect plug
- **WHEN** the manifest declares `hardware-observe` (manual-connect) and the app uses it
- **THEN** the plug is connected before the scan and no denial is recorded for it

#### Scenario: Seccomp denial
- **WHEN** an app's syscall is blocked and logged as `audit: type=1326`
- **THEN** the denial is recorded with that app

#### Scenario: Container can't enforce confinement
- **WHEN** `snap debug confinement` prints `partial`
- **THEN** results carry a `confinement-not-enforced` diagnostic, `clean` is false, and no strict scan runs

#### Scenario: Kernel log unreadable
- **WHEN** the user can't read the host's kernel log
- **THEN** results carry a `denial-log-unreadable` diagnostic, `clean` is false, and no strict scan runs

#### Scenario: Messages suppressed
- **WHEN** a `kauditd_printk_skb: N callbacks suppressed` line appears after an app's run started
- **THEN** that app is run again and the results are merged
