# Hard runtime integrations: audio, printing, Bluetooth, networking, desktop

Read this when the app uses one of these. Plugging the interface is only part of the job.
The app also needs its **client libraries in the snap**, and on Ubuntu Core **another snap
must provide the slot**. Which slots snapd provides itself comes from snapd's base
declarations (`interfaces/builtin/*.go`, `master`).

## Who provides the slot

| Interface | Regular Ubuntu | Ubuntu Core |
|---|---|---|
| `audio-playback`, `audio-record` | the system | a sound-server snap (for example `pulseaudio`) in the model |
| `pipewire` | the system | a snap that provides the slot, in the model |
| `alsa`, `opengl`, `camera` | the system | the system |
| `bluez` | the system | the `bluez` snap |
| `network-manager` | the system | the `network-manager` snap |
| `modem-manager` | the system | the `modem-manager` snap |
| `cups` | always the `cups` snap | the `cups` snap |
| `wayland` | the desktop session | a compositor snap (`ubuntu-frame`); see `ubuntu-core-graphics.md` |
| `x11`, `desktop` | the desktop session | no system slot: don't plug them for Core. X11 apps run under `mir-x11-kiosk` inside the snap (`ubuntu-core-graphics.md`) |
| `serial-port`, `gpio`, `i2c`, `spi` | the gadget | the gadget (name the slot in `notes[]`) |

For an `ubuntu-core` target, add a `notes[]` entry for every slot another snap must
provide, naming that snap, so it can go in the model and the gadget's `connections:`.

## Audio

- **Plug `audio-playback`** (and `audio-record` for microphones; that one is
  manual-connect). Use `alsa` only for raw device access, such as low-latency pro audio.
- **Stage the client library.** The interface only opens the socket: stage `libpulse0`
  for PulseAudio-API apps. On desktops that run PipeWire, `pipewire-pulse` (the Ubuntu
  default) serves PulseAudio clients, so the same library works.
- **ALSA apps** (`libasound2` without PulseAudio support) need routing through the sound
  server rather than raw `alsa`. Stage `libasound2` (`libasound2t64` on 24.04 and later) and `libasound2-plugins`, ship an
  `etc/asound.conf` containing
  `pcm.!default { type pulse }` and `ctl.!default { type pulse }`, and set
  `environment: ALSA_CONFIG_PATH: $SNAP/etc/asound.conf`. Add layouts so alsa-lib finds
  its plugins and data:
  `/usr/lib/$CRAFT_ARCH_TRIPLET_BUILD_FOR/alsa-lib → bind $SNAP/usr/lib/$CRAFT_ARCH_TRIPLET_BUILD_FOR/alsa-lib`
  and `/usr/share/alsa → bind $SNAP/usr/share/alsa`.
- **Services can't reach a desktop user's sound server.** A system service runs as root,
  outside any user session, so on a desktop it can't play to that user's PulseAudio or
  PipeWire. Run it as a user service (`apps[].service.daemon-scope: user`), or make it a
  command app. On Ubuntu Core a sound-server snap typically runs system-wide, so a system
  service can use it; check the provider snap you put in the model.

## Printing

Plug `cups` (submit jobs; auto-connects to the `cups` snap), never `cups-control`, which
is printer administration. Stage the CUPS client library (`libcups2`; `libcups2t64` on 24.04 and later). The
`cups` snap must be installed, on desktops too.

## Bluetooth, networking, modems

Use the D-Bus API interfaces (`bluez`, `network-manager`, `modem-manager`), not raw
`bluetooth-control` or `network-control`, unless the app really is a stack or a
firewall. On Ubuntu Core the matching snap must be in the model.

## Opening URLs and files, notifications (desktop only)

`desktop` gives `xdg-open` (snapd hands the URL to the host), notifications and portals.
File pickers go through the XDG desktop portal, so the app reaches files the user picks
without `home` or `removable-media`; the desktop extensions set the toolkits up for it.
Neither exists on Ubuntu Core.
