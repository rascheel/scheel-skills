# Snapcraft Reference (core22 / core24 / core26)

Field syntax for `snapcraft.yaml` on the bases this pipeline produces. Syntax is the same
on all three bases. What changes between bases is the `base:` value and **package names**,
which follow the base's Ubuntu release:

| Base | Ubuntu release |
|---|---|
| `core22` | 22.04 (jammy) |
| `core24` | 24.04 (noble) |
| `core26` | 26.04 |

Use the analysis's `snap.base` as-is. In OCI mode the `docker-to-snap` scaffold's `base:`
(currently `core26`) is preserved. Before relying on a package name, check it against the
release of the snap's base.

## Top-Level Fields

```yaml
name: my-app               # snap name: lowercase, hyphens, max 40 chars
base: core26               # snap.base from the analysis, verbatim
# build-base: only valid with base: bare — never set it for core22/24/26
version: '1.0.0'           # semver or 'git' (resolved at build time)
title: My App              # lint warning if absent; human-readable display name
summary: One-line summary  # max 79 chars
description: |
  Multi-line description.
# license: GPL-2.0-or-later  # lint warning if absent; only add when the
#                             # packaged app's license is unambiguous from
#                             # the codebase (source headers, COPYING file, etc.)
# contact: https://...       # lint warning if absent
# issues: https://...        # lint info if absent
# source-code: https://...   # lint info if absent
grade: stable              # stable | devel
confinement: strict        # strict | classic | devmode (devmode = testing only)

# Optional top-level plugs (shared across all apps):
plugs:
  network:
  home:

# Optional top-level slots (for D-Bus services the snap exposes):
slots:
  my-dbus-service:
    interface: dbus
    bus: session
    name: com.example.MyApp
```

---

## Apps Section

Each binary or service the snap exposes is an `apps` entry.

```yaml
apps:
  my-app:
    command: bin/my-app          # path relative to $SNAP
    plugs:                       # interfaces this app needs
      - network
      - home
    environment:
      MY_VAR: "value"

  my-daemon:
    command: bin/my-daemon
    daemon: simple               # simple | forking | oneshot | notify
    restart-condition: always    # always | on-failure | on-abnormal | never
    stop-command: bin/my-daemon --stop   # optional graceful stop
    plugs:
      - network-bind
```

**Daemon types:**
- `simple` — process stays in foreground; snapd tracks it directly
- `forking` — process calls `fork()` and the parent exits; snapd tracks the child
- `oneshot` — runs once and exits; snapd considers it healthy on exit 0
- `notify` — uses `sd_notify` to signal readiness

---

## Parts Section

### Choosing a plugin

The analyzer decides, records `build.plugin_reason`, and this skill renders the plugin
exactly. The policy:

- **Use the language plugin when the build is standard and its default build step stays.**
  Plugin keys and extra steps after `craftctl default` still count as keeping it. You pick
  up upstream plugin fixes for free.
- **Use `nil` when the recipe would replace the plugin's build step**, or override its
  toolchain or install layout. Once a recipe fights the plugin, changes to the plugin are
  what break it, so spell the build out instead.
- **Use `dump` for prebuilt files.**
- Plugins differ between bases: check with `snapcraft plugins --base <base>` (snapcraft 9 renamed `list-plugins`).

### nil Plugin

The plugin for builds that would otherwise replace a language plugin's build step: pinned
or vendored toolchains, project build scripts, multi-step pipelines. All build steps go in
`override-build`.

```yaml
parts:
  my-app:
    plugin: nil
    source: .
    build-packages:
      - build-essential
      - libssl-dev
    stage-packages:
      - libssl3
    override-build: |
      # Example: Go app
      go build -o $CRAFT_PART_INSTALL/bin/my-app ./cmd/my-app

      # Example: Make-based app
      make
      make install DESTDIR=$CRAFT_PART_INSTALL PREFIX=/

      # Example: Python app
      pip install . --prefix=$CRAFT_PART_INSTALL

      # Example: copy scripts
      install -Dm755 my-script.sh $CRAFT_PART_INSTALL/bin/my-script
```

**Key environment variables available in override steps** (core22 and later use the
`CRAFT_` names; the old `SNAPCRAFT_` names are core20-era and should not be written):
- `$CRAFT_PART_INSTALL` — destination dir; install everything here
- `$CRAFT_PART_SRC` — unpacked source directory
- `$CRAFT_PART_BUILD` — build working directory
- `$CRAFT_PROJECT_DIR` — project root
- `$CRAFT_STAGE` — the shared staging area (read other parts' output from here)
- `$CRAFT_PRIME` — the prime directory (in `override-prime`)
- `$CRAFT_ARCH_TRIPLET_BUILD_FOR` — e.g. `aarch64-linux-gnu`, for library paths

### dump Plugin

Use for pre-built binaries or when the snap is just a collection of files.

```yaml
parts:
  my-app:
    plugin: dump
    source: .                  # or a URL, or a local path
    source-type: local         # local | git | tar | zip | deb | rpm
    stage:
      - bin/
      - lib/
      - share/
    prime:
      - bin/
      - lib/
```

### Language Plugins

Use these when the project builds the ecosystem's standard way (see "Choosing a plugin"). They handle environment variables and install paths, and pick up plugin fixes without recipe changes. Some don't install their toolchain: `go`, `meson`, `dotnet`, `maven` and `gradle` need it in `build-snaps` or `build-packages` (the analysis records it in `build.build_snaps`/`build_packages`).

**go:**
```yaml
parts:
  my-app:
    plugin: go
    source: .
    build-snaps:
      - go/latest/stable   # the go plugin doesn't install Go itself
```

**python:**
```yaml
parts:
  my-app:
    plugin: python
    source: .
    python-packages:
      - requests
    stage-packages:
      - python3
```

**node:**
```yaml
parts:
  my-app:
    plugin: npm
    source: .
    npm-node-version: '20.11.0'
```

**cmake:**
```yaml
parts:
  my-app:
    plugin: cmake
    source: .
    cmake-parameters:
      - -DCMAKE_INSTALL_PREFIX=/
    build-packages:
      - cmake
      - build-essential
```

---

### Build mechanics

**Pin every remote source**, or the build isn't reproducible:

| Source | Pin with |
|---|---|
| git | `source-tag: v1.2.3` (or `source-commit: <sha>`); `source-depth: 1` for speed; `source-submodules: []` to skip submodules |
| tarball / zip / deb | `source-checksum: sha256/<hash>` |
| subdirectory of a repo | `source-subdir: path/in/repo` (keeps `source:` at the repo root) |

**Other part keys:**
- `build-environment:` sets variables for the plugin's build without replacing its build
  step, which is how a standard build stays on its plugin (`- CGO_ENABLED: "0"`,
  `- GOFLAGS: "-trimpath"`).
- `override-stage:` runs after `stage`, like `override-build` and `override-prime`
  (start with `craftctl default`).
- `package-repositories:` (top level) adds an apt repository or PPA for `build-packages`
  and `stage-packages`: `- {type: apt, ppa: owner/name}`, or a `url` with its `key-id`.

**Version from the source,** instead of a fixed `version:`:

```yaml
adopt-info: my-app
parts:
  my-app:
    override-pull: |
      craftctl default
      craftctl set version="$(git describe --tags --always)"
```

**`assumes` is mostly automatic.** snapcraft adds `command-chain` when any app or hook uses
one, and `snapd2.74` for `success-exit-status`. Add other entries only for snapd features
the snap needs that snapcraft doesn't infer.

**Leave out:**
- `epoch:`, unless the snap's data format changes incompatibly and there's a migration
  plan. Users can't refresh across epochs without a revision that reads both formats.
- `components:`, which isn't generally available yet.

## Layouts

Use layouts when an app hardcodes paths that are inaccessible under strict confinement.

**snapd's rules.** A layout breaking any of these is rejected:

| # | Rule | Example rejected |
|---|---|---|
| 1 | The target is not in or under `/dev`, `/proc`, `/sys`, `/media`, `/run`, `/var/run`, `/tmp`, `/var/lib/snapd`, `/lib/firmware`, `/usr/lib/firmware`, `/lib/modules`, `/usr/lib/modules`, `/var/snap`, `/home`, `/boot` or `/lost+found` | `/run/myapp`, `/tmp/myapp`, `/home/root` |
| 2 | The target's top-level directory already exists in the base: `bin`, `etc`, `lib`, `lib64`, `meta`, `mnt`, `opt`, `root`, `sbin`, `snap`, `srv`, `usr`, `var` or `writable`. This applies **at any depth**: a layout can't create a new top-level directory | `/nix/store`, `/data/db`, `/docker-entrypoint-initdb.d` |
| 3 | The target is not under another snap's `/snap/<name>` | `/snap/other-snap/current/lib` |
| 4 | The target is not under another layout's target | `/usr/share/myapp/data` when `/usr/share/myapp` is laid out |
| 5 | `bind`, `bind-file` and `symlink` sources start with `$SNAP`, `$SNAP_DATA` or `$SNAP_COMMON` | `bind: $XDG_RUNTIME_DIR/x`, `bind: $SNAP_USER_DATA/x`, `bind: /opt/host` |
| 6 | Each entry uses exactly one of `bind` (directory), `bind-file` (file), `symlink`, or `type: tmpfs` | an entry with both `bind` and `symlink` |
| 7 | A `$SNAP` source exists in the built snap, as a directory for `bind` and a file for `bind-file` | `bind: $SNAP/usr/share/x` when nothing primes `usr/share/x` |

**Allowed:** everything else, including `/usr/lib/<triplet>/<dir>`, `/usr/bin/<tool>`,
`/lib/...`, `/bin/...`, `/etc/<app>`, `/var/lib/<app>`, `/usr/share/<app>` and `/opt/<app>`.

**The skills' own extra rule:** don't lay out a whole top-level directory (`/opt`, `/usr`,
`/etc`). snapd allows it, but it hides the base's copy. Lay out the subdirectory the app
needs instead.

**When the errors show up:** current snapd checks rules 1–7 during `snap pack`, which
`snapcraft pack` runs, so a bad layout fails the build. Older snapd versions may only
fail at install or first run, with a `snap-confine` "cannot create layout" error.

Source: snapd `snap/validate.go` (`layoutRejectionList`, `ValidateLayoutAll`,
`ValidateLayout`) and `snap/pack/pack.go` (`validateLayoutPaths`), checked at `master`
`b7574cf` (2026-10-15). `scripts/patch_snapcraft.py` enforces rules 1–5 and the extra rule.

**For a rejected path,** point the app somewhere else rather than laying it out: an env
var, a CLI flag or a config entry pointing at `$SNAP_COMMON/<path>` (writable) or
`$SNAP/<path>` (read-only). For pidfiles under `/var/run`, pass
`--pidfile $SNAP_DATA/...`. For sockets or scratch space under `/run` or `/tmp`, use
`$XDG_RUNTIME_DIR` or `$SNAP_DATA` directly in the app's config, because `/tmp` is
already private to the snap.

```yaml
layout:
  /etc/my-app:
    bind: $SNAP_DATA/etc/my-app     # writable, persists across updates
  /var/lib/my-app:
    bind: $SNAP_DATA/var/lib/my-app
  /usr/share/my-app:
    bind: $SNAP/usr/share/my-app    # read-only from snap package
  /usr/lib/$CRAFT_ARCH_TRIPLET_BUILD_FOR/my-plugins:
    bind: $SNAP/usr/lib/$CRAFT_ARCH_TRIPLET_BUILD_FOR/my-plugins   # /usr/lib is allowed
  /etc/my-app/my-app.conf:
    bind-file: $SNAP_DATA/etc/my-app.conf   # a single file
  /var/cache/my-app:
    type: tmpfs                     # ephemeral, private to the snap
  /usr/bin/xkbcomp:
    symlink: $SNAP/usr/bin/xkbcomp
```

**Path variables:**
- `$SNAP` — read-only snap package contents
- `$SNAP_DATA` — writable, persists across updates (`/var/snap/<name>/current`)
- `$SNAP_COMMON` — writable, shared across snap versions (`/var/snap/<name>/common`)
- `$SNAP_USER_DATA` — per-user writable, versioned (`~/snap/<name>/current`)
- `$SNAP_USER_COMMON` — per-user writable, shared across versions

---

## Extensions

Extensions add plugs, environment, command chains and build setup for a stack. **Render
exactly the extensions the analysis lists in `apps[].extensions`, and never add one.** The
analyzer has already applied the target-OS rule:

| Target OS | Rule |
|---|---|
| `ubuntu` (desktop / server) | A GUI app uses the desktop extension that matches its toolkit and base: `gnome` (GTK), `kde-neon-6` (Qt6), `kde-neon` (Qt5, core22 only). The runtime comes from a content snap, which keeps the snap small. If no extension exists for that toolkit on the base, the analysis stages the libraries instead. |
| `ubuntu-core` | **No desktop extensions.** `gpu` is the only extension allowed (it wires in the base's GPU content snap). Graphical apps follow `ubuntu-core-graphics.md`. |

```yaml
apps:
  my-gui-app:
    command: bin/my-app
    extensions: [gnome]          # only because the analysis lists it
```

`snapcraft expand-extensions` shows exactly what an extension injects.

---

## Stage vs Prime

Each part runs **pull → build → stage → prime**:

1. **Build** installs the part's files into its own `$CRAFT_PART_INSTALL`.
2. **Stage** copies every part's install tree into **one shared directory**, `$CRAFT_STAGE`.
   Later parts build against it: a part with `after: [lib-part]` finds `lib-part`'s
   headers and libraries there. It's also where parts collide. If two parts stage the same
   path with different contents, the build fails, and a `stage:` filter on one of the parts
   is the fix.
3. **Prime** copies from stage into `$CRAFT_PRIME`, which becomes the `.snap`. Only what's
   primed ships.

So the two keywords do different jobs:

| Keyword | Filters | Use it to |
|---|---|---|
| `stage:` | what this part puts in the shared staging area | resolve a file conflict between parts, or keep files out of what later parts build against |
| `prime:` | what this part ships in the final snap | drop build-only files (headers, static libs, pkg-config, docs) that later parts still needed at build time |

Rules of thumb:
- **Filter once, at the right stage.** If a file isn't needed by other parts or at run time,
  leave it out of `stage:`. If it's needed to build but not to run, keep it staged and
  leave it out of `prime:`. Don't repeat the same list in both.
- **Prefer exclusions** (`-path`). Listing only what you include (`bin/`, `lib/`) silently
  drops anything new upstream adds, such as data files, plugins or locale files.
- Both take paths relative to the part's install tree. `*` globs and `-` exclusions work in
  both. An include list and exclusions can be mixed, and a file must pass both.
- To delete files after priming (for example docs from every part), use a final
  `cleanup` part with `after:` on everything and an `override-prime` that runs
  `craftctl default`, then removes from `$CRAFT_PRIME`.

```yaml
parts:
  libfoo:
    plugin: cmake
    source: libfoo/
    prime:                       # headers are needed to build my-app, not to run it
      - -usr/include
      - -usr/lib/*/pkgconfig
      - -usr/lib/*/*.a

  my-app:
    after: [libfoo]              # builds against libfoo from $CRAFT_STAGE
    plugin: nil
    source: .
    override-build: |
      make install DESTDIR=$CRAFT_PART_INSTALL
    stage:                       # conflicts with a file libfoo already stages
      - -usr/share/doc/libfoo
```

---

## Common stage-packages

| Need | Package |
|------|---------|
| TLS / HTTPS | `libssl3`, `ca-certificates` |
| DNS resolution | `libnss-resolve` or `libc6` (usually included via base) |
| ICU / Unicode | `libicu70` (22.04), `libicu74` (24.04); check the version on 26.04 |
| Zlib | `zlib1g` |
| SQLite | `libsqlite3-0` |
| GTK3 | `ubuntu` target: the analysis normally lists the `gnome` extension; otherwise `libgtk-3-0` (22.04) / `libgtk-3-0t64` (24.04 and later) |
| Qt6 | `ubuntu` target: the analysis normally lists `kde-neon-6`; otherwise stage `qt6-wayland` and the Qt6 libs |
| Python 3 | `python3` (`python3-distutils` exists only up to 22.04) |
| curl/libcurl | `libcurl4` |

---

## Full Minimal Example

```yaml
name: my-tool
base: core26
version: '0.1.0'
summary: A minimal CLI tool
description: |
  Does something useful from the command line.
grade: stable
confinement: strict

apps:
  my-tool:
    command: bin/my-tool
    plugs:
      - network
      - home

parts:
  my-tool:
    plugin: nil
    source: .
    build-packages:
      - build-essential
    override-build: |
      make
      install -Dm755 my-tool $CRAFT_PART_INSTALL/bin/my-tool
```
