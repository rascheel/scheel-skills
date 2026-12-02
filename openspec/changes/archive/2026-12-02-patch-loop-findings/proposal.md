## Why

The denial-patch loop was tested by removing `hardware-observe` from the sample Go snap.
It converged as designed (iteration 1 found the `/proc/interrupts` denial for both apps,
snapcraft-author patched and rebuilt, iteration 2 was clean), but showed:

- The daemon reads the file only per request, so an idle daemon produced no denial; the
  validator had to `curl` it. A bare CLI run also never exercises a `serve` subcommand.
- The patcher took one `--app` per run, so patching two apps overwrote `.bak` with the
  half-patched file; it also re-indented lists and moved the blank line after a list.
- The host log keeps denials from earlier containers of the same name; cleanup examples
  lacked the `local:` prefix; the devmode check assumed every CLI accepts `--help`.

## What Changes

- snap-validator runs each recorded usage form, sends daemons real requests, always filters
  with `--since`, excludes `snap-update-ns` lines, and notes the `local:` prefix on cleanup.
- `patch_snapcraft.py` accepts repeated `--app`, keeps snapcraft's list indentation and the
  trailing blank line; snapcraft-author says to repeat `--app` and to delete `.bak`.

## Capabilities

### Modified Capabilities
- `snap-validator`, `snapcraft-author`

## Impact

Skills and the patcher script (two new tests). No schema change.
