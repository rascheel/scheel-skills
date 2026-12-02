## ADDED Requirements

### Requirement: Apps are exercised as upstream uses them
In the strict scan, the skill SHALL run each command app in every usage form the analysis records (subcommands such as `serve` included) and SHALL make each daemon do real work, for example with a request to its port, rather than only letting it idle. It SHALL report which forms it ran.

#### Scenario: Daemon that reads a file only per request
- **WHEN** a daemon reads `/proc/interrupts` only when it serves a request and lacks the plug for it
- **THEN** the validator sends it a request and records the denial
