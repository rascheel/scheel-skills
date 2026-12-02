## ADDED Requirements

### Requirement: Apps are run as installed
The skill SHALL run each app with `snap run <snap-name>.<app>`, which also resolves an app named like its snap, SHALL record the app's own exit status rather than a pipeline's, and SHALL restart each daemon after the strict-scan plug connections so the scan exercises it with its plugs connected.

#### Scenario: App named like its snap
- **WHEN** the snap `irqwatch` has an app `irqwatch`
- **THEN** the validator runs it as `snap run irqwatch.irqwatch` and it starts

#### Scenario: Daemon started before its plugs were connected
- **WHEN** a daemon started at install and §3.0 then connected its manual plug
- **THEN** the validator restarts it before collecting denials
