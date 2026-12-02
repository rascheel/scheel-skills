# Ubuntu Core: what a snap must not do

> Shared reference. An identical copy lives in `snap-analyzer/references/` and
> `snapcraft-author/references/`; keep the two in sync. Read it only when
> `snap.target_os` is `ubuntu-core`.

Ubuntu Core is not a general-purpose Linux you customize from inside an app. The OS is
made of snaps (kernel, base, gadget, snapd), the root filesystem is read-only, and the
device is defined by its **model** and **gadget**. A snap that treats the device like a
normal server works in devmode and then fails strict, or fails on the device. Each row
below is a habit to replace.

| Don't | Why | Do instead |
|---|---|---|
| Create, change or delete users (`useradd`, `usermod`, `userdel`) | A strict snap can't change the host's user database. `account-control` is for device-management agents only (see `snap-analyzer/references/device-agents.md`) | `system-usernames: _daemon_` plus `setpriv` (snapcraft-author `references/system-usernames-guide.md` §9) |
| Write config or state to `/etc`, `/var/lib`, `/opt` or other host paths | The root filesystem is read-only, and confinement blocks host paths anyway | `$SNAP_DATA` (per revision) or `$SNAP_COMMON` (kept across revisions). Use a layout only when the app hardcodes the path |
| Change system settings directly (hostname, timezone, network, time) | Those files belong to the OS | The matching interface (`hostname-control`, `timezone-control`, `network-setup-control` for netplan, `time-control`), or leave it to the device's own configuration (`snap set system …`) |
| Install packages at runtime (`apt`, `dpkg`, `pip install` into the system) | Ubuntu Core has no package manager and no writable system paths | Bundle everything at build time with `stage-packages` and parts |
| Add or edit host systemd units, cron jobs or udev rules | Snaps can't modify the host's init or device setup | `apps.<name>.daemon` for services, `timer:` for schedules, `snapctl start/stop/restart` from hooks, and the gadget for device rules (`custom-device`) |
| Load kernel modules with `modprobe` / `insmod` | Raw module control is privileged and not auto-connected | `kernel-module-load` (declares specific modules; privileged) or ship the module in the kernel/gadget |
| Seed device settings or interface connections from an app's install hook | Device setup isn't the app's job, and hooks run on every install, including on other devices | Gadget `defaults:` for the snap's options, gadget `connections:` for interface connections (subject to the snaps' declarations), and the model's snap list |
| Rely on `snap connect` for manual interfaces | No one is there to run it on an unattended device | Gadget `connections:`, or a Store-granted auto-connection in the snap declaration. List every manual interface the snap needs in `notes[]` |
| Block or defer refreshes from inside the snap | Refreshes are part of how Core stays secure. The `gate-auto-refresh` hook is permanently disabled in snapd | Survive refreshes (`pre-refresh`/`post-refresh` hooks, `restart-condition`). Device-level refresh control belongs to the device owner or a device agent (`snap-analyzer/references/device-agents.md`) |
| Assume `snapctl model` works | Only gadget and kernel snaps, snaps from the model's brand, or snaps with `snapd-control` may read it | Don't base app behavior on it. Where the iot-example-graphical-snap install hook uses it to choose `daemon=true`, set the default in the gadget's `defaults:` too (see `ubuntu-core-graphics.md`) |
| Use classic confinement | Classic snaps don't install on Ubuntu Core (the contract schema rejects it) | Strict plus interfaces |

**When the app really needs one of these,** say so in `notes[]` and the report instead of
working around it. It usually means the job belongs in the gadget, the model, or a
device-management snap, not in this app.
