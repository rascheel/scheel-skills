## Why

A full OCI run (`nginx:1.27` through snap-builder) built and served traffic, but hit:

- snap-builder stopped on an empty directory, cloned the private docker-to-snap over HTTPS
  (fails), and assumed the project root stays put (docker-to-snap writes a subfolder).
- snap-oci-analyzer delegated to a skill that doesn't exist, read stop signal and ports from
  the wrong `config.json` keys, compared glibc with the build host instead of the base, had
  no method for nginx's config-file privilege drop, and restored `/dev/stdout` log
  symlinks, which crash under snapd's unit (journald sockets, ENXIO).
- The patcher wrote `override-build: |4`, which doesn't parse (from the last change's
  indentation setting).
- The install-hook additions were appended after the generated hook's early `exit 0`; the
  clean commands used `--build-for`, which `snapcraft clean` rejects.
- The validator gave a devmode crash a diagnostic (so snap-builder would stop rather than
  build-fix), the container's rsyslog flooded the audit rate limit (19 denials a minute;
  masking rsyslog and syslog.socket gives 0), and `initgroups` EPERM was undocumented
  (snapd allows only `setgroups(0, …)`).

## What Changes

Fixes for each item above in snap-builder, snap-oci-analyzer, snapcraft-author,
snap-validator, the shared guides, the patcher (re-parse check with default-style
fallback, new test) and the schema (`system_usernames.method` gains `config_file`).

## Capabilities

### Modified Capabilities
- `snap-builder`, `snap-oci-analyzer`, `snapcraft-author`, `snap-validator`

## Impact

Skills, references, patcher, schema 1.6 (additive enum value).
