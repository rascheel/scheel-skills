## Why

A review of the skills, checked against snapd and snapcraft source, found:

- **The strict scan ran in devmode.** The devmode crash check reinstalls the snap with
  `--devmode`, and nothing reinstalled it strict, so the "strict" scan ran with nothing
  enforced.
- **The denial loop couldn't converge.** Declared manual-connect plugs were never
  connected, so they showed up as denials the patch step couldn't fix (the plug is already
  there), until the 5-iteration cap.
- **Seccomp denials were missed and snappy-debug was misused.** The journal grep looked for
  the word "seccomp", which seccomp audit lines (`type=1326`) don't contain; snappy-debug
  was installed with apt (it's only a snap) and run in ways that capture nothing.
- **The interpreter recipe produced binaries that can't start.** It set the ELF
  interpreter to `$SNAPCRAFT_PART_INSTALL/…`, a build-container path; the kernel reads it
  literally. Its "ET_EXEC only" filter never matched anything (`readelf` prints `DYN` for
  position-independent executables).
- **Interface tables named interfaces that don't exist** (`system-mount`,
  `kernel-keyring`, `perf-event`, `bpf`, `etc-passwd`, `system-dbus`, `ptrace`,
  `device-control`, `raw-io`, `tty-control`, `ipc`, `calendar-services`).
- **Debugging stopped at snappy-debug.** Nothing covered `snap run --strace`,
  `--debug-log`, `--trace-exec`, `--gdbserver`, `snap changes` or `snap debug confinement`.

## What Changes

- snap-validator reinstalls strict, checks `snap debug confinement`, connects declared
  plugs before the strict scan, captures AppArmor and seccomp lines from a start time, and
  installs snappy-debug as a snap. New `references/debugging.md` maps symptoms to tools.
- The devmode description, the seccomp and capability tables and the interface catalog are
  corrected against snapd `interfaces/builtin`.
- override-steps-guide (both copies) uses the runtime interpreter path, selects
  executables by their INTERP header, and uses `CRAFT_` variables throughout.

## Capabilities

### Modified Capabilities
- `snap-validator`: devmode check evidence, and the strict scan's setup.

## Impact

snap-validator, snapcraft-author and snap-oci-analyzer references, snap-builder's final
report. No schema change.
