## Why

An audit of CI/CD, hard runtime integrations and snap size found:

- **Licenses go missing in two ways.** The Ubuntu Core graphics recipe copied the
  example's `cleanup` part, which deletes every `usr/share/doc/*/copyright`. And Go, Rust
  and bundled-JavaScript builds compile their dependencies in, so those licenses never
  reach the snap; nothing generated them.
- **Audio and similar integrations were covered as interface names only.** The skills
  didn't say which client libraries to stage, how to route ALSA apps through the sound
  server, that system services can't reach a desktop user's sound server, or that on
  Ubuntu Core another snap must provide the slot (snapd provides `audio-playback`,
  `bluez`, `network-manager`, `modem-manager`, `wayland`, `x11` and `desktop` only on
  classic; `cups` always comes from the `cups` snap).
- **There was no CI guidance at all**, and the snap-publisher reference listed a token
  permission that doesn't exist (`package_upload`; snapcraft's is `package_push`).

## What Changes

- snap-analyzer adds a dependency-license step for compiled-in dependencies and names
  slot providers on Ubuntu Core. A new `runtime-integration.md` reference covers audio,
  printing, Bluetooth, networking and desktop integration.
- `apps[].service` accepts `daemon-scope` (still schema 1.6, which hasn't been released).
- The graphics recipe keeps copyright files.
- snap-publisher gains `ci-cd.md` (canonical/action-build and action-publish, scoped
  credentials, other architectures, LXD testing in CI), and snap-builder offers it at the
  end.

## Capabilities

### New Capabilities

_None._

### Modified Capabilities

- `snap-analyzer`: dependency licenses; slot providers on Ubuntu Core.
- `pipeline-contracts`: `daemon-scope` in `apps[].service`.

## Impact

- **Skills:** `snap-analyzer` (`SKILL.md`, checklist, new `runtime-integration.md`,
  graphics reference), `snapcraft-author` (graphics reference), `snap-publisher`
  (`SKILL.md`, new `ci-cd.md`, permissions table), `snap-builder` (`SKILL.md`).
- **Schemas:** `daemon-scope` added to `apps[].service`.
