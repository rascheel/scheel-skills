## Why

A triage of every snapcraft.yaml key (snapcraft `schema/snapcraft.json` at `2e22eb7`, and
craft-parts `PartSpec`) against the skills found two groups that matter:

- **Service behavior is lost.** The analysis can say an app is a service (`daemon`), but
  not how it starts, stops, restarts, refreshes or is scheduled. Upstream systemd units
  say all of this (`Restart=`, `RestartSec=`, `KillSignal=`, `TimeoutStopSec=`,
  `WatchdogSec=`, `ExecReload=`, `.timer` and `.socket` units, `After=`). The skills
  already read those units, then drop everything but the service type, so a packaged
  service quietly behaves differently from upstream. `install-mode: disable` and
  `refresh-mode` also matter on Ubuntu Core.
- **Build mechanics are undocumented.** Nothing tells snapcraft-author to pin remote
  sources (`source-tag`, `source-commit`, `source-checksum`), and nothing covers
  `source-subdir`, `build-environment`, `adopt-info`, `package-repositories` or
  `override-stage`. `epoch` and `components` aren't mentioned at all.

## What Changes

- **New optional field `apps[].service` (schema 1.6, additive).** It holds snapcraft's own
  service keys and nothing else: `install-mode`, `refresh-mode`, `restart-condition`,
  `restart-delay`, `stop-mode`, `stop-timeout`, `start-timeout`, `watchdog-timeout`,
  `success-exit-status`, `stop-command`, `reload-command`, `post-stop-command`, `timer`,
  `before`, `after`, `sockets`, `activates-on`, `bus-name` (and later `daemon-scope`). Enums and duration formats
  match snapcraft's schema. It is valid only on service apps (`daemon` set).
- **snap-analyzer maps upstream units to those keys** with a short table, records only
  what upstream states (never invented defaults), and converts systemd durations to
  snapd's format. snap-oci-analyzer maps the image's `StopSignal` to `stop-mode`.
- **snapcraft-author renders `apps[].service` as-is** on the app.
- **The snapcraft reference gains a compact "build mechanics" section**: source pinning,
  `source-subdir`, `build-environment`, `adopt-info`, `package-repositories`,
  `override-stage`, plus one line each on `epoch` (avoid) and `components` (not
  supported yet). It also notes what snapcraft adds to `assumes` by itself.
- **The contract gate's fallback checker** learns `additionalProperties: false` and
  `pattern`, so it enforces the new field without `jsonschema`.

## Capabilities

### New Capabilities

_None._

### Modified Capabilities

- `snap-analyzer`: new service-settings requirement; schema version 1.6.
- `snap-oci-analyzer`: `stop-mode` from `StopSignal`; schema version 1.6.
- `snapcraft-author`: renders `apps[].service`.
- `pipeline-contracts`: schema version 1.6, with the service-only rule.

## Impact

- **Skills:** `snap-analyzer` (`SKILL.md`, `references/analysis-checklist.md`),
  `snap-oci-analyzer` (`SKILL.md`, `references/analysis-output-contract.md`),
  `snapcraft-author` (`SKILL.md`, `references/snapcraft-reference.md`), `snap-builder`
  (schema version).
- **Schemas:** `schema/snap-analysis.schema.json` 1.6, examples, `validate_contracts.py`,
  `schema/README.md`.
- **Not affected:** `snap-validator`, `snap-trimmer`, `snap-publisher`.
