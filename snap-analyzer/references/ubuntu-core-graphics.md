# Graphical snaps for Ubuntu Core / IoT

> Shared reference. An identical copy lives in `snap-analyzer/references/` and
> `snapcraft-author/references/`; keep the two in sync.
>
> Built from https://github.com/canonical/iot-example-graphical-snap, branches `24/main`
> (aebaf44, 2026-11-16) and `26/main` (3445be3, 2026-10-01). Upstream guide:
> https://mir-server.io/docs/developer-guide.

Use this reference when `snap.target_os` is `ubuntu-core` and an app draws to a display.
On `ubuntu` targets, use the desktop extension for the toolkit instead (see the
snapcraft reference).

## How the examples are organised

Branches are named `<base>/<example>`. `<base>` is `20`, `22`, `24` or `26`, matching
`core20` to `core26`. `<base>/main` is the generic template. Each other branch adds one
toolkit on top of it. To start a snap, take `<base>/main` for the snap's base and merge in
the toolkit branch's changes.

| Toolkit | 24 branch | 26 branch |
|---|---|---|
| GTK3 | `24/GTK3-mastermind`, `24/GTK3-adventure` | `26/GTK3-mastermind`, `26/GTK3-adventure` |
| Qt6 | `24/Qt6-example` | `26/Qt6-example` |
| Qt5 | `24/Qt5-bomber` | `26/Qt5-example` |
| Flutter | `24/Flutter-demo` | `26/Flutter-demo` |
| Electron | `24/Electron-quick-start` | `26/Electron-quick-start` |
| Native EGL/Wayland | `24/native-glmark2` | `26/native-glmark2` |
| X11-only app | `24/x11-glxgears` | `26/x11-glxgears` |

The 20 and 22 branches also have SDL2 and Wine examples. There are none for 24 or 26.

## The pattern every example shares

### Wayland client of a compositor

The app is a Wayland client. The compositor (Ubuntu Frame, or the older `mir-kiosk`) is a
**separate snap** that provides the `wayland` slot. The app snap never ships a compositor.
X11-only apps are the exception: they run under `mir-x11-kiosk`, staged from the
`mir-team/dev` PPA (see the x11 branch).

### The `gpu` extension provides the graphics libraries

Each graphical app declares `extensions: [gpu]`. This is **the one extension allowed on
Ubuntu Core targets**: it wires in the GPU content snap for the base and is how the
upstream examples get Mesa. It is not a desktop extension, so it carries no GTK or Qt
runtime. Desktop extensions (`gnome`, `kde-neon`, …) stay banned on Ubuntu Core.

### Plugs

| Plug | Why |
|---|---|
| `opengl` | GPU device access |
| `wayland` | connect to the compositor's socket |
| `gpu-2404` (core24) / `gpu-2604` (core26) | GPU userspace content snap; the name follows the base |

Plus whatever the app needs on its own (for example `browser-support`, `network` and
`network-bind` for Electron).

### Two apps: a command and a `daemon`

```yaml
apps:
  <snap-name>:
    extensions: [gpu]
    command-chain: &_command-chain
      - bin/wayland-launch
    command: &_command <path to the app>
    plugs: &_plugs
      - opengl
      - wayland
    environment: &_environment
      XDG_DATA_HOME: $SNAP_USER_DATA
      XDG_DATA_DIRS: $SNAP/usr/share

  daemon:
    extensions: [gpu]
    daemon: simple
    restart-delay: 3s
    restart-condition: always
    command-chain: *_command-chain
    command: *_command
    plugs: *_plugs
    environment: *_environment
```

The same app is shipped twice: as a command for testing on a desktop, and as a service
that starts on boot on a Core device. A **`daemon` snap option** chooses between them:

- The `install` hook sets `daemon=true` on Ubuntu Core and `daemon=false` on classic Ubuntu,
  using `snapctl model` and its `classic:` field. It runs only when the option is unset.
  **Caveat:** snapd lets only gadget and kernel snaps, snaps from the model's brand, or
  snaps with `snapd-control` read the model. For any other publisher `snapctl model` fails,
  the hook falls back to `daemon=false`, and the kiosk never starts on the device. Unless
  the snap's publisher is the device brand, also set the default in the gadget:
  `defaults: { <snap-id>: { daemon: true } }`.
- The `configure` hook validates `true`/`false`, then runs `snapctl start --enable` or
  `snapctl stop --disable` on the service.

In the analysis this means: `config_options[]` contains `daemon` (boolean,
`source: "snapctl"`), and `hooks[]` contains `install` and `configure`. The hook bodies
come from the example's `snap/hooks/` rather than the generic configure-hook template.

### Launch helpers (the `setup` part)

```yaml
  setup:
    plugin: dump
    source: wayland-launch
    override-build: |
      # The plugs needed to run Wayland. (wayland-launch checks them, setup.sh connects them)
      PLUGS="opengl wayland gpu-2604"        # gpu-2404 on core24; add the app's own plugs
      sed --in-place "s/%PLUGS%/$PLUGS/g" $CRAFT_PART_BUILD/bin/wayland-launch
      sed --in-place "s/%PLUGS%/$PLUGS/g" $CRAFT_PART_BUILD/bin/setup.sh
      craftctl default
    stage-packages:
      - inotify-tools
```

Copy `wayland-launch/bin/wayland-launch` and `wayland-launch/bin/setup.sh` from the example:
- `wayland-launch` (the command chain) warns about unconnected plugs. It waits for the real
  `XDG_RUNTIME_DIR` and the Wayland socket to appear (with `inotifywait`), points
  `WAYLAND_DISPLAY` at it, unsets `DISPLAY`, then runs the app.
- `setup.sh` is a helper for users. It runs `snap connect` on each plug, trying
  `ubuntu-frame` then `mir-kiosk` as the `wayland` provider.

### Environment, layouts and shared parts

`<base>/main` also carries:
- **Global `environment:`**: `XDG_CACHE_HOME`, `XDG_CONFIG_HOME`, `XDG_CONFIG_DIRS`,
  `XDG_DATA_DIRS` and `XKB_CONFIG_ROOT`, all pointing inside the snap.
- **`layout:`**: binds for `/usr/share/fonts`, `/usr/share/icons`, `/usr/share/sounds` and
  `/etc/fonts`. GTK apps also bind `gdk-pixbuf-2.0`, `gtk-3.0`, `/usr/share/mime` and
  `/etc/gtk-3.0`. **core26 adds `/usr/libexec/glycin-loaders`.**
- **The `gsettings+pixbuf+immodules` part** (GTK apps): compiles gsettings schemas, builds
  the immodules cache and indexes pixbuf loaders. Its build package is
  `libgdk-pixbuf2.0-0` on core24 and `libgdk-pixbuf-2.0-0` on core26.
- **A `cleanup` part**, ordered `after:` everything else, that removes unused
  `usr/share` directories in `override-prime`. **Don't copy its `rm -rf … doc …` as-is:**
  it deletes every package's `usr/share/doc/*/copyright`, which must ship. Drop `doc`
  from the `rm` list and add, after it:
  ```bash
  find "$CRAFT_PRIME/usr/share/doc" -type f ! -name copyright -delete
  find "$CRAFT_PRIME/usr/share/doc" -type d -empty -delete
  ```
- `compression: lzo` (faster start-up) and `platforms: amd64, armhf, arm64`.

## Toolkit differences (relative to `<base>/main`)

| Toolkit | What changes |
|---|---|
| GTK3 | Stage the app package plus `xkb-data`; add a layout for the app's `/usr/share/<app>` if it reads data there |
| Qt6 | Drop the GTK part and GTK layouts; stage `qt6-wayland` and `xkb-data`; app env `QT_QPA_PLATFORM: wayland`, `QT_PLUGIN_PATH`, `QT_QPA_PLATFORM_PLUGIN_PATH`, `QML2_IMPORT_PATH` under `$SNAP/usr/lib/$CRAFT_ARCH_TRIPLET_BUILD_FOR/qt6/` |
| Flutter | `plugin: flutter`; build-packages `cmake`, `pkg-config`, `libgtk-3-dev`; stage `libgtk-3-0t64`, `libgl1`, `xkb-data`; env `GDK_GL: gles` |
| Electron | Extra plugs `browser-support`, `network`, `network-bind` (also in `PLUGS`); env `GTK_USE_PORTAL: 0`, `GDK_GL: gles`; stage NSS/ATK/CUPS/GTK/ALSA libs and `xkb-data`; a small wrapper script as the command |
| Native EGL | Drop the GTK part and GTK layouts; command is the binary with full-screen flags |
| X11 only | Add `package-repositories` for the `mir-team/dev` PPA, stage `mir-x11-kiosk`; command chain adds `bin/setup-mir`, `bin/setup-x11` and `usr/bin/mir-x11-kiosk-launch`; plug `network-bind`; X11 layouts for `xkbcomp`, `/usr/share/X11` and `xkeyboard-config-2` |

## Checks before relying on this

- **New base.** If the snap's base has no `<base>/main` branch, stop and record in
  `notes[]` that no example exists for it. Don't guess the `gpu-NN04` name.
- **Check the toolkit branch, not only `main`.** Package names shift between bases (for
  example `libgtk-3-0` vs `libgtk-3-0t64`, `libgdk-pixbuf2.0-0` vs `libgdk-pixbuf-2.0-0`).
