# AppArmor Denial → Snap Interface Reference

Use this table when `snappy-debug` does not provide an explicit `suggested plug:` line.
Match the denial message against the **Denial keyword / path pattern** column and add the
corresponding interface to the app that triggered it.

---

## Network

| Denial keyword / path pattern | Snap interface |
|---|---|
| `network` (TCP/UDP connect/bind) | `network` |
| `network-bind` (listening on a port) | `network-bind` |
| `network-control` (routing, iptables) | `network-control` |
| `network-observe` (read-only netlink) | `network-observe` |
| `netlink` socket access | `network` or `network-control` |
| `/etc/resolv.conf` read | `network` |

---

## Files & Storage

| Denial keyword / path pattern | Snap interface |
|---|---|
| `/home/**` read/write | `home` |
| `/media/**`, `/mnt/**`, `/run/media/**` | `removable-media` |
| `/etc/**` write | Usually a `layout` or `$SNAP_DATA` instead. `system-files` (write needs Store review); `account-control` only for user-database changes by device agents |
| `/var/log/**` read | `log-observe` (read-only; for writing, log to stdout/the journal or `$SNAP_COMMON`) |
| `/proc/**` read | `system-observe` |
| `/sys/**` read | `hardware-observe` |
| `/dev/sda*`, `/dev/nvme*` | `block-devices` |
| `/run/udev/**` | `hardware-observe` |

---

## System & Process

| Denial keyword / path pattern | Snap interface |
|---|---|
| `ptrace` | `system-observe` allows read-only `ptrace (read)` for process listings. Attaching to other processes (`gdb -p`, `strace -p`) has no general interface |
| `signal` (sending to other processes) | `process-control` |
| `mount` / `umount` | `mount-observe` (read the mount table) or `mount-control` (mount) |
| `pivot_root`, `chroot` | No general interface (only `docker-support` and similar super-privileged ones) |
| `/proc/sys/kernel/**` write | Depends on the setting; most aren't writable from a strict snap. Check which interface's policy lists the path |
| `sys_admin` capability | No interface grants it on its own: find the operation behind it (mounting → `mount-control`, …) |
| `sys_ptrace` capability | No general interface |
| `sys_nice` capability | `process-control` |

---

## Hardware & Devices

| Denial keyword / path pattern | Snap interface |
|---|---|
| `/dev/tty*`, `/dev/pts/*` | `opengl` (if GPU) or `raw-input` |
| `/dev/input/**` | `raw-input` |
| `/dev/video*` | `camera` |
| `/dev/snd/**`, `/dev/dsp*` | `audio-playback` / `audio-record` |
| `/dev/bus/usb/**` | `raw-usb` |
| `/dev/i2c-*` | `i2c` |
| `/dev/spi*` | `spi` |
| `/dev/gpio*` | `gpio` |
| `/dev/dri/**`, `/dev/mali*` | `opengl` |
| `/sys/class/power_supply/**` | `hardware-observe` |
| Bluetooth socket | `bluetooth-control` |

---

## D-Bus

| Denial keyword / path pattern | Snap interface |
|---|---|
| D-Bus session bus access | `unity7` (legacy) or a custom `content` interface |
| D-Bus system bus access | The service's own interface (`network-manager`, `bluez`, `upower-observe`, …), or `dbus` for a specific well-known name |
| `org.freedesktop.NetworkManager` | `network-manager` |
| `org.freedesktop.UPower` | `upower-observe` |
| `org.freedesktop.login1` | `login-session-observe` |
| `org.freedesktop.PolicyKit1` | `polkit` |

---

## IPC & Sockets

| Denial keyword / path pattern | Snap interface |
|---|---|
| `/run/snapd-snap.socket` | built-in (no extra plug needed) |
| `/run/user/*/pulse` (PulseAudio) | `audio-playback` / `audio-record` |
| `/run/user/*/pipewire-*` | `audio-playback` / `audio-record` |
| `/tmp/.X*` (X11) | `x11` |
| Wayland socket | `wayland` |
| `/run/dbus/system_bus_socket` | As for system bus access above |

---

## SecComp Denials

SecComp denials indicate a blocked syscall. They appear in the journal as `audit: type=1326 …
syscall=<number>` (the line doesn't contain the word "seccomp"); snappy-debug names the
syscall. Interface names below are checked against snapd's `interfaces/builtin` (`master`).
Common cases:

| Denied syscall | Snap interface |
|---|---|
| `clone` with `CLONE_NEWUSER`, `unshare` | `userns` |
| `keyctl`, `add_key`, `request_key` | Blocked by default; only `docker-support`, `greengrass-support` and `dm-crypt` allow them |
| `perf_event_open` | `system-trace` |
| `bpf` | `system-trace` (tracing) or `network-control` (networking) |
| `io_uring_*` | Not in the default policy; only `steam-support` touches it. A layout can't help with a syscall |

---

## Tips

- When in doubt, run `snap interface <interface-name>` inside the container to see exactly
  what paths and capabilities the interface grants before adding it.
- Some interfaces are auto-connected on install (e.g., `network`, `home` on Ubuntu Desktop);
  others require manual connection or store review (`raw-usb`, `block-devices`, etc.).
- If no interface maps to the denial, the snap may need a `layout:` stanza or a custom
  AppArmor snippet — escalate to the snap author.
