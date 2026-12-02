# Codebase Analysis Checklist for Snap Packaging

Work through each section. Record findings — they drive every decision in snapcraft.yaml.

---

## 0. Base and Target OS

Base evidence, strongest first (SKILL.md Step 1b):

- [ ] An existing `snap/snapcraft.yaml`, `snapcraft.yaml` or `.snapcraft.yaml`? → use its `base:`
- [ ] CI runs on a fixed Ubuntu image (`runs-on: ubuntu-24.04`, `image: ubuntu:24.04` in
  GitLab CI, a Launchpad recipe series)? → that release. `ubuntu-latest` is **not** evidence:
  it moves over time
- [ ] Dockerfile or devcontainer `FROM ubuntu:<release>` / `FROM ubuntu:<codename>`? → that release
- [ ] README or docs name a supported Ubuntu release ("tested on 24.04")? → that release
- [ ] A dependency version that only one release provides (for example a minimum GTK,
  Qt, glibc or Python version newer than the older base ships)? → the oldest release that
  meets it
- [ ] None of the above? → `core26` (the default)

Release → base: 22.04 (jammy) → `core22`, 24.04 (noble) → `core24`, 26.04 → `core26`.

Target OS signals for `ubuntu-core`:

- [ ] Gadget snap, model assertion (`*.model`, `model.json`) or `ubuntu-image` config in the repo?
- [ ] Docs or config mention Ubuntu Frame, `ubuntu-frame`, `mir-kiosk` or a kiosk deployment?
- [ ] A graphical app that upstream runs full screen as a service, with no desktop session?
- [ ] Docs describe deploying to Ubuntu Core or to IoT / embedded devices?

- [ ] The app manages other snaps or the device (fleet/OTA agent, calls the snapd API)? → read `device-agents.md`; this doesn't by itself mean `ubuntu-core`

None of these → `ubuntu`. Arm hardware alone is **not** a signal: plenty of arm64 machines
run regular Ubuntu.

---

## 1. Language and Runtime

- [ ] `go.mod` / `go.sum` present? → Go application
- [ ] `setup.py`, `pyproject.toml`, `requirements.txt`, or `*.py` entry point? → Python application (`plugin: python`; or `plugin: uv` if `uv.lock` is present, `plugin: poetry` if `[tool.poetry]` in pyproject.toml)
- [ ] `package.json`? → Node.js application
- [ ] `Cargo.toml`? → Rust application
- [ ] `Makefile`, `CMakeLists.txt`, or `meson.build`? → C/C++ application
- [ ] `configure.ac`, `Makefile.am`, `autogen.sh`, or `bootstrap`? → C/C++ autotools project
- [ ] `*.pro` file? → Qt/qmake application
- [ ] `pom.xml`? → Java/Maven application
- [ ] `build.gradle` or `build.gradle.kts`? → Java/Kotlin Gradle application
- [ ] `build.xml`? → Java Ant application
- [ ] `Gemfile` or `*.gemspec`? → Ruby application
- [ ] `SConstruct` or `SConscript`? → SCons build
- [ ] `*.csproj`, `*.fsproj`, or `*.sln`? → .NET/C# application
- [ ] `pubspec.yaml`? → Flutter/Dart application
- [ ] Pre-compiled binary already in repo? → `dump` plugin candidate
- [ ] Shell scripts only, no build step? → `dump` plugin (or `nil` with `cp` in `override-build` if files need transformation)
- [ ] What runtime version is required? (`.python-version`, `.nvmrc`, `go.mod go 1.X`, etc.)
- [ ] Do any shipped helper scripts have a `#!/usr/bin/perl`, `#!/usr/bin/env python3`, or
  similar interpreter shebang? Check whether that interpreter is already pulled in by the
  detected build system (the plugin table in section 2) — if not, add a `notes[]` entry
  flagging the missing `stage-packages` dependency (e.g. a `#!/usr/bin/perl` helper shipped
  alongside a Go binary, with no Perl toolchain anywhere in the build).

---

## 2. Build System

Find the plugin for the project's build, then apply the policy in SKILL.md Step 3: **the language plugin when the build is standard and its default build step stays; `nil` (with the whole build in `override_build_extra`) when the recipe would replace that step.** The right-hand column is what the `nil` build looks like.

| Build system | Language plugin | `nil` + `override-build` equivalent |
|---|---|---|
| `go.mod` | `plugin: go` | `go build -o $CRAFT_PART_INSTALL/bin/<name> ./...` |
| `setup.py` / `pyproject.toml` | `plugin: python` | `pip install . --prefix=$CRAFT_PART_INSTALL` |
| `pyproject.toml` (Poetry) | `plugin: poetry` (use `poetry-with` to include extra dependency groups) | `poetry export -f requirements.txt -o req.txt && pip install -r req.txt --prefix=$CRAFT_PART_INSTALL` |
| `uv.lock` (uv) | `plugin: uv` (installs venv directly into `$CRAFT_PART_INSTALL`; `UV_FROZEN=true` by default) | `uv sync --frozen && cp -r .venv $CRAFT_PART_INSTALL/` |
| `package.json` | `plugin: npm` | `npm ci && npm run build && cp -r dist $CRAFT_PART_INSTALL/...` |
| `Cargo.toml` | `plugin: rust` | `cargo build --release && install -Dm755 target/release/<name> $CRAFT_PART_INSTALL/bin/<name>` |
| `CMakeLists.txt` | `plugin: cmake` | `cmake -B build && cmake --build build && cmake --install build --prefix /` |
| `meson.build` | `plugin: meson` | `meson setup build && meson compile -C build && meson install -C build` |
| `Makefile` | `plugin: make` (requires `install` target + `DESTDIR` support) | `make && make install DESTDIR=$CRAFT_PART_INSTALL PREFIX=/` |
| `configure.ac` / `autogen.sh` | `plugin: autotools` (provides autoconf, automake, libtool) | `./configure && make && make install DESTDIR=$CRAFT_PART_INSTALL` |
| `*.pro` (Qt) | `plugin: qmake` (default Qt 5; set `qmake-major-version: 6` for Qt 6) | `qmake && make && make install DESTDIR=$CRAFT_PART_INSTALL` |
| `pom.xml` (Maven) | `plugin: maven` (add `maven` to `build-packages`; stage `default-jre-headless`; use `maven-use-wrapper: true` if project has `mvnw`) | `mvn package && install -Dm644 target/*.jar $CRAFT_PART_INSTALL/jar/` |
| `build.gradle` (Gradle) | `plugin: gradle` (stage `default-jre-headless`) | `gradle build && install -Dm644 build/libs/*.jar $CRAFT_PART_INSTALL/jar/` |
| `build.xml` (Ant) | `plugin: ant` (stage `default-jre-headless`; add `ant` to `build-packages`) | `ant && install -Dm644 *.jar $CRAFT_PART_INSTALL/jar/` |
| `Gemfile` (Ruby) | `plugin: ruby` (set `ruby-version`; optionally `ruby-use-bundler: true`) | `bundle install --path $CRAFT_PART_INSTALL` |
| `SConstruct` / `SConscript` | `plugin: scons` (add `scons` to `build-packages`) | `scons && scons install DESTDIR=$CRAFT_PART_INSTALL` |
| `*.csproj` / `*.sln` (.NET) | `plugin: dotnet` (provide `dotnet-sdk` snap or `dotnet8` build-package) | `dotnet publish -c Release -o $CRAFT_PART_INSTALL/bin` |
| `pubspec.yaml` (Flutter) | `plugin: flutter` (pulls Flutter from GitHub; set `flutter-channel`; defaults to `lib/main.dart` entry point) | n/a |
| Pre-compiled binary | (none — use `dump`) | n/a |
| Shell scripts only | (none — use `dump` or `nil`) | `install -Dm755 *.sh $CRAFT_PART_INSTALL/bin/` |

Signals that force `nil`:
- [ ] The build only works through a project script or Makefile that does more than the plugin's standard command (downloads a toolchain, runs code generation first, passes flags the plugin has no key for)?
- [ ] A vendored or pinned compiler/runtime the plugin can't select?
- [ ] Several languages or build systems in one build?
- [ ] Most installed files must be moved after install?
- [ ] The plugin isn't listed by `snapcraft plugins --base <base>` (snapcraft 9 renamed `list-plugins`)?

None of these → the language plugin. Record the deciding fact in `build.plugin_reason`.

---

## 3. Entry Points

- [ ] What is the main executable name? (check `Makefile install` targets, `setup.py console_scripts`, `package.json bin`, README "Usage" section)
- [ ] Is there more than one binary? (each gets its own entry under `apps`)
- [ ] Does the binary need environment variables at runtime? (`environment:` in the app or part)
- [ ] Does it reference config files relative to `$HOME`? → will need layout or `$SNAP_USER_DATA`
- [ ] Does it reference config files in `/etc/<appname>`? → will need layout mapping

---

## 3a. Confinement Decision

Answer these before choosing `strict` vs `classic`. Default to `strict` — only escalate to `classic` if one of the classic signals below is clearly present.

**Classic confinement signals (if any apply, use `classic`):**
- [ ] Does the app spawn **arbitrary host executables** from the user's `PATH` that are unknown at packaging time? (e.g. a text editor calling language servers like `rust-analyzer`, `clangd`, `pyright`; a shell exec-ing user commands; a build tool invoking the user's compiler)
- [ ] Is it a **shell or terminal multiplexer**? (bash, zsh, fish, tmux, screen — must exec arbitrary host programs)
- [ ] Is it a **developer toolchain** — compiler, linker, build system, debugger, or REPL — that chains arbitrary host tools?
- [ ] Is it a **package manager** or **CI runner** that must read/write arbitrary filesystem paths not predictable at packaging time?
- [ ] Does the README or documentation explicitly say it integrates with tools the user installs separately on their system?

**Strict confinement is fine when:**
- The app only accesses files the user explicitly opens (image editors, document editors, media players)
- External integrations go through well-defined interfaces (network, D-Bus, audio)
- Any companion tools can be bundled in the snap or accessed via a content snap

> **Note:** Classic snaps require manual review and approval by the Snap Store team before distribution. Always note this requirement in `SNAP_PACKAGING.md` when using `classic`.

---

## 4. Service / Daemon Detection

### 4a. App type: command, service, or both

Decide from how upstream expects the app to be run, not from how the README describes it.
A "web server" or "file server" that users run on a directory they choose is a command.

1. **Find upstream's main usage.** Check README usage examples, `--help`/usage text, man
   pages and bundled unit files. Record it in `notes[]`, for example
   `upstream usage: darkhttpd <wwwroot> [--port N]`.
2. **Command app when each run takes user-chosen arguments.** If the main usage takes
   arguments the user picks per run (a path to serve, input files, a port flag) and runs
   in the foreground, ship a command app (`daemon: null`).
   - Its command passes arguments through: the binary itself, or a wrapper ending in
     `exec "$SNAP/<path>/<binary>" "$@"`.
   - Don't hardcode a root directory, file or flag the user would normally choose.
3. **Add a service app only for a real signal:**
   - a bundled systemd unit (`*.service`) or init script;
   - a documented service mode, such as `ollama serve`;
   - a fixed config file the app reads at startup (for example `/etc/<app>/<app>.conf`);
   - upstream docs saying it should start on boot.

   Calling the app a "server" is not a signal by itself.
4. **Both apply → ship both.** Name the command app after the binary and the service app
   `daemon` (`snap.<snap>.daemon`). If upstream ships separate binaries for the two (for
   example `foo` and `food`), name each app after its binary instead.
5. **Service only → record why.** Allow it only when upstream is purely a service, for
   example it takes no arguments and reads only its config or snap options. Say so in
   `notes[]`.
6. **Record the decision** and the signal behind it in `notes[]`, for example
   `command app only: upstream runs it on a chosen directory and ships no unit file`.

### 4b. Service details (service apps only)

- [ ] Does the process stay in the foreground (`daemon: simple`) or fork and daemonize (`daemon: forking`)?
- [ ] Does it have a `--daemon` / `--no-daemon` / `--foreground` flag? (A `--daemon` flag means it *can* fork; it is not a signal to add a service.)
- [ ] Does the app's default config need changes to run in a snap (for example absolute paths outside writable areas)? → The `install` hook seeds a corrected config to `$SNAP_COMMON`, and the daemon's wrapper or command points at it so the user can edit it freely after install. A port below 1024 needs changing only when the process is non-root when it binds (see the `network-bind` note in `snap-interfaces-catalog.md`); if you pick a different port anyway, for example to avoid clashing with a host service, record why in `notes[]`.
- [ ] Does the app (or a wrapper or sourced helper) call `snapctl get`, or does the plan seed options with `snapctl set`? Plan a `snapctl get` wrapper only for a service app that §4a justified, and record why in `notes[]`; never add snap options to give a plain command a fixed configuration. → Record each option in top-level `config_options[]` with its key, type (record `true`/`false` flags as `boolean`), default, and whether a running daemon must restart to pick up a change (`restart_required`). Any recorded option requires the `configure` hook; any non-null default requires the `install` hook.
- [ ] Is there an upstream unit (`*.service`, `*.timer`, `*.socket`) or documented service behavior? → Record **only what it states** in `apps[].service`, using the table below. Name the source file in `notes[]`. Leave everything else unset so snapd's defaults apply.

| Upstream (systemd) | `apps[].service` key | Conversion |
|---|---|---|
| `Restart=` | `restart-condition` | Same names; `no` → `never` |
| `RestartSec=` | `restart-delay` | Duration (below) |
| `KillSignal=` / `KillMode=` | `stop-mode` | `KillMode=process` + `KillSignal=SIGINT` → `sigint`; `KillSignal=SIGINT` alone → `sigint-all`; `KillMode=process` alone → `sigterm`. Only TERM, HUP, USR1, USR2 and INT exist; drop any other signal and note it |
| `TimeoutStopSec=` / `TimeoutStartSec=` | `stop-timeout` / `start-timeout` | Duration |
| `WatchdogSec=` (with `Type=notify`) | `watchdog-timeout` | Duration |
| `SuccessExitStatus=` | `success-exit-status` | Numbers only (1–255); drop signal names |
| `ExecStop=` / `ExecReload=` / `ExecStopPost=` | `stop-command` / `reload-command` / `post-stop-command` | Rewrite the path to where the binary lives in the snap (`bin/app reload`), as for `command` |
| `After=` / `Before=` naming **another service in this snap** | `after` / `before` | Use the snap's app names; ignore host units (`network.target`) |
| `.timer` `OnCalendar=` | `timer` (on a `oneshot` service) | `daily` → `00:00`; `weekly` → `mon,00:00`; `hourly` → `00:00-24:00/24`; `*-*-* 02:30` → `02:30`. `OnBootSec=`/`OnUnitActiveSec=` have no snapd equivalent: note them |
| `.socket` `ListenStream=` | `sockets: {<name>: {listen-stream: …}}` | Paths go under `$SNAP_DATA` or `$SNAP_COMMON` |
| `Type=dbus` + `BusName=` | `bus-name` (and `daemon: dbus`) | Also needs a `dbus` slot |
| Off until enabled (docs say "enable with …") | `install-mode: disable` | Prefer this to a hook that stops the service |
| Must keep running across refreshes (long jobs, active sessions) | `refresh-mode: endure` | Only with a stated reason; otherwise leave unset |
| `systemctl --user` unit, or the service needs the user's session (desktop audio, the session bus) | `daemon-scope: user` | See `runtime-integration.md` |

**Durations** use snapd's format: `<n>` followed by `ns`, `us`, `ms`, `s` or `m`, up to five
parts, and **no hours**. systemd `90` → `90s`, `1min 30s` → `1m30s`, `1h` → `60m`,
`infinity` → leave unset. The contract schema rejects anything else.

---

## 5. Desktop GUI Detection

- [ ] `.desktop` file present?
- [ ] Uses GTK (`gtk`, `gi.repository`, `libgtk`)? → see the extension rules below
- [ ] Uses Qt (`PyQt`, `PySide`, `libqt`)? → see the extension rules below
- [ ] Uses Flutter or Electron? → on `ubuntu-core`, see `ubuntu-core-graphics.md` (both have examples there)
- [ ] Renders OpenGL/Vulkan? → `opengl` plug (on `ubuntu-core`, also the `gpu` extension; see below)
- [ ] Plays or records audio? → `audio-playback` / `audio-record` plugs
- [ ] Uses Wayland? → `wayland` plug
- [ ] Uses X11? → `x11` plug
- [ ] Uses D-Bus session bus? → `desktop` plug (grants session dbus access)

**Extensions by target OS** (record them in `apps[].extensions`):

| Toolkit | `ubuntu` target | `ubuntu-core` target |
|---|---|---|
| GTK3 / GTK4 | `gnome` (core22 and core24; for core26, confirm with `snapcraft list-extensions` first) | no desktop extension: `gpu` + staged libs, per `ubuntu-core-graphics.md` |
| Qt6 | `kde-neon-6` (core22 and core24; for core26, confirm with `snapcraft list-extensions` first) | same as above |
| Qt5 | `kde-neon` (core22 only) | same as above |
| Other / none | no extension; stage libs | same as above |

- On `ubuntu`, if `snapcraft list-extensions` doesn't list the extension for the chosen
  base, stage the libraries and record that in `notes[]`. Never use an extension built for
  another base.
- On `ubuntu-core`, `gpu` is the only extension allowed. Any other fails the contract schema.

---

## 6. Network Access

- [ ] Opens TCP/UDP connections outbound (HTTP, WebSocket, gRPC, etc.)? → `network` plug
- [ ] Listens on a port? → `network-bind` plug
- [ ] Interacts with NetworkManager via D-Bus? → `network-manager` plug
- [ ] Manages firewall rules or raw sockets? → `network-control` plug

---

## 7. Filesystem Access

- [ ] Reads from `$HOME` or user directories? → `home` plug
- [ ] Reads/writes removable media (`/media`, `/mnt`, `/run/media`)? → `removable-media` plug
- [ ] Declare `home` and `removable-media` only on apps that can actually reach those paths, typically a command app the user runs on a path they choose. A service with a fixed root under `$SNAP_COMMON` never needs them, and a root service's `home` reaches only `/root`.
- [ ] Writes to `/etc/<appname>` (hardcoded path)? → use `layout` to remap to `$SNAP_DATA`
- [ ] Writes to `/var/lib/<appname>` (hardcoded path)? → use `layout` to remap to `$SNAP_DATA`
- [ ] Reads `/proc` or `/sys` for system info? → `system-observe` or `hardware-observe` plug
- [ ] Mounts filesystems? → `mount-observe` or may need `system-files`

---

## 8. Hardware and Device Access

Check source code, config files, and README for references to:

| Device pattern | Interface |
|---|---|
| `/dev/ttyS*`, `/dev/ttyUSB*`, `/dev/ttyACM*` | `serial-port` |
| Raw USB (`libusb`, `/dev/bus/usb`) | `raw-usb` |
| Bluetooth (`libbluetooth`, BlueZ D-Bus) | `bluetooth-control` |
| Camera/webcam (`/dev/video*`, V4L2) | `camera` |
| GPIO (`/sys/class/gpio`, `/dev/gpiomem`) | `gpio` |
| I2C (`/dev/i2c-*`) | `i2c` |
| SPI (`/dev/spidev*`) | `spi` |
| CUDA / GPU compute | `opengl` |

---

## 9. System Interaction

- [ ] Calls `setuid`/`setgid` or manages other processes? → `process-control` plug
- [ ] Uses `ptrace` (debugger, profiler)? → `ptrace` plug
- [ ] Reads hardware info (`dmidecode`, `lshw`, SMBIOS)? → `hardware-observe` plug
- [ ] Modifies network interfaces? → `network-control` plug
- [ ] Reads system logs (`/var/log`, `journalctl`)? → `log-observe` plug
- [ ] Uses `mount`/`umount`? → `mount-observe` (read) or `system-files` (write)
- [ ] Manages system time? → `time-control` plug

---

## 10. D-Bus Usage

- [ ] Connects to session D-Bus for desktop integration? → `desktop` plug covers most session D-Bus
- [ ] Connects to system D-Bus for a specific service?
  - `org.freedesktop.NetworkManager` → `network-manager` plug
  - `org.freedesktop.login1` → `login-session-observe` plug
  - `org.freedesktop.UDisks2` → `udisks2` plug
  - `org.freedesktop.hostname1` / `org.freedesktop.locale1` → `hostname-control` / `locale-control`
- [ ] Exposes its own D-Bus service? → needs `slots` section (or `dbus` interface slot)

---

## 11. Audio and Media

- [ ] Plays audio (PulseAudio, PipeWire, ALSA)? → `audio-playback` plug
- [ ] Records audio (microphone)? → `audio-record` plug
- [ ] Any audio, printing, Bluetooth, NetworkManager/ModemManager, or desktop `xdg-open`/portals? → read `runtime-integration.md` for the libraries to stage and, on Ubuntu Core, which snap must provide the slot
- [ ] Accesses webcam? → `camera` plug
- [ ] Decodes video (hardware-accelerated)? → `opengl` plug (for VA-API/VDPAU)

---

## 12. Location Services

- [ ] Requests GPS or geolocation data? → `location-observe` plug
- [ ] Manages location sources? → `location-control` plug

---

## 13. Dependencies and Staging

- [ ] What shared libraries does the binary link? (check `ldd output` if binary available, or `LDFLAGS` / `pkg-config` usage in build)
- [ ] Are there shared libraries that must be bundled? → add to `stage-packages` on the part
- [ ] Are there data files, icons, `.desktop` files, or config templates to include? → `override-build` copies them
- [ ] Does it need fonts? → `stage-packages: [fonts-*]` or `fontconfig` layout
- [ ] Does it need locale data? → `stage-packages: [locales]` + `LANG` environment variable
- [ ] Are there build-time-only tools (compilers, code generators)? → `build-packages` (not staged)
