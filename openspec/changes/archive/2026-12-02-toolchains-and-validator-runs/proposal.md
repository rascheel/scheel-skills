## Why

A full snap-builder run on a sample Go project (a command plus an HTTP service from an
upstream systemd unit, reading `/proc/interrupts`) passed, but showed:

- The go plugin installs no Go (craft-parts declares no build snaps or packages and checks
  `go` is present); the analysis listed none, so the author had to add one. meson, dotnet,
  maven and gradle are the same.
- `snapcraft list-plugins` was renamed to `snapcraft plugins` (snapcraft 9).
- The schema had no field for upstream build flags (a Makefile's version stamp).
- go-licenses fails on the project's own license text if it can't classify it, and ran
  unpinned (`@latest`).
- The validator ran apps as `<snap>.<app>`, which doesn't exist for an app named like its
  snap; a `| head` pipeline hid the exit status; `lxc profile show default` read the default
  remote's profile; `snap start` didn't restart a daemon that started before its plugs were
  connected.

## What Changes

- snap-analyzer records the plugin's toolchain (`build.build_snaps`) and upstream build
  flags (`build.build_environment`, using `$SNAPCRAFT_PROJECT_VERSION`), uses
  `snapcraft plugins`, and pins go-licenses with `--ignore` for the project's own module.
- Schema 1.6 (unreleased) gains `build.build_snaps` and `build.build_environment`; the
  fallback validator checks schema-valued `additionalProperties`.
- snapcraft-author renders both fields and adds neither on its own.
- snap-validator runs apps with `snap run`, keeps the exit status, checks
  `local:default`, restarts daemons after connecting plugs, and waits after setup.

## Capabilities

### Modified Capabilities
- `snap-analyzer`, `snapcraft-author`, `snap-validator`

## Impact

Skills and schema 1.6 (additive). No change for analyses without the new fields.
