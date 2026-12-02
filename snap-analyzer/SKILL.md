---
name: snap-analyzer
description: >
  Pipeline stage, normally run by snap-builder. Scans a source-code project
  and writes snap-analysis.json: base, target OS, plugin, apps, interfaces, hooks, layouts
  and confinement. Never writes snapcraft.yaml. WHEN: analyze a project for snap
  packaging, which snap interfaces or plugs does this need.
license: "Apache-2.0"
metadata:
  author: "Canonical"
  version: "1.9.2"
  summary: "Scans a codebase and writes snap-analysis.json — a structured packaging specification consumed by snapcraft-author, including target_arch for cross-arch builds."
  tags:
    - snap
    - snapcraft
    - analysis
    - canonical
    - linux
---

# Snap Analyzer

Scans the current project directory and writes a `snap-analysis.json` — a complete
packaging specification that the `snapcraft-author` skill consumes to generate
`snapcraft.yaml`, lifecycle hooks, and a packaging guide.

> **Where the file goes:** write it to a project-scoped path under `/tmp`, not the
> project root — it is a transient hand-off artifact, not a project deliverable, so it
> never pollutes the repo or gets committed by accident. The canonical path is:
>
> ```
> /tmp/snap-analysis-<dirname>.json     where <dirname> = basename of the project dir
> ```
>
> Compute it once and reuse it verbatim (the `snapcraft-author` skill reads the same path):
>
> ```bash
> ANALYSIS_FILE="/tmp/snap-analysis-$(basename "$PWD").json"
> ```

---

## Step 1: Codebase Analysis

Read `references/analysis-checklist.md` and work through every section systematically.
Inspect actual files — `Makefile`, `go.mod`, `package.json`, `*.service`, `CMakeLists.txt`,
source imports, README — before drawing conclusions. Do not ask the user for information
that can be read from the repository.

Record findings for:

- **Language / runtime** — Go, Python, Node.js, C/C++, Rust, Java, shell, etc.
- **Build system** — make, cmake, meson, cargo, go build, npm/yarn, setuptools, etc.
- **Entry points** — binary names, wrapper scripts, systemd units
- **App type** — command, service, desktop GUI, or several. Decide it from upstream's main
  usage (README examples, `--help`, man pages, bundled unit files), not from what the README
  calls the app: an app run with user-chosen arguments in the foreground is a command app,
  and a service app needs a real signal (bundled unit or init script, documented service
  mode, fixed startup config, or start-on-boot docs). See `references/analysis-checklist.md`
  §4a, and record the usage in `notes[]`
- **System resources accessed** — network sockets, filesystem paths, devices, D-Bus,
  audio, display server, secrets, hardware, etc.
- **Hardcoded paths** — `/etc/<name>`, `/var/lib/<name>`, `/run/<name>`, etc.
- **Version** — from `go.mod`, `package.json`, `CMakeLists.txt`, `setup.py`, a `VERSION`
  file, or the most recent git tag
- **Shipped script interpreters** — shebang lines on any helper script that ends up in the
  shipped `apps[]` surface, cross-checked against the build-system-inferred `stage_packages`
  (see the checklist's shebang item)

---

## Step 1b: Choose the Base and the Target OS

**Inputs from the caller.** snap-builder may pass a base or a target OS the user chose.
Use what it passes as-is, and record "user chose it" as the reason. Detect only what it
didn't pass.

**Base:** use the first of these that applies, and record it in `snap.base_reason`:

1. **An existing manifest.** The `base:` of `snap/snapcraft.yaml`, `snapcraft.yaml` or
   `.snapcraft.yaml` in the project. Reason: "existing snap/snapcraft.yaml declares core24".
2. **The Ubuntu release the project targets.** See checklist §0 for the signals (CI runner
   images, Dockerfile `FROM ubuntu:` lines, minimum library versions). Map 22.04 → `core22`,
   24.04 → `core24`, 26.04 → `core26`. Reason: name the evidence, for example
   "CI runs on ubuntu-24.04".
3. **Otherwise `core26`.** Reason: "default: nothing in the repository points to an Ubuntu
   release".

Never record `core20` or older for a new snap; record `core22` as the oldest. If the
evidence points to an older release, use `core22` and say why in `notes[]`.

**Target OS:** record `snap.target_os` and `snap.target_os_reason`.

- **`ubuntu-core`**: only for a real signal (checklist §0): gadget or model assertions in
  the repository, Ubuntu Frame or `mir-kiosk` in the docs or config, or a graphical app
  that upstream runs full screen as a service (a kiosk).
- **`ubuntu`** (desktop or server): every other case.

The target OS decides the rules for extensions, graphics and confinement in the steps
below. **On `ubuntu-core`, also read `references/ubuntu-core-rules.md`** before deciding
hooks, wrappers, layouts or config: it lists what a snap must not do on a Core device
(create users, write host paths, rely on manual `snap connect`, …) and what to record
instead. snap-builder shows the base and the target OS with their reasons to the user before
packaging, so write reasons a person can check.

---

## Step 2: Determine Confinement

**Always default to `strict` confinement.** Classic confinement must only be considered
when the app genuinely cannot operate within the snap interface system even after interfaces
are applied. The primary signal is: **does the app need to exec arbitrary host binaries
that cannot be known at packaging time?**

| App type | Classic potentially needed |
|---|---|
| Text editors / IDEs, shells, debuggers, terminal multiplexers | Yes — spawn arbitrary host programs |
| Compiler/toolchain, build systems, package managers | Yes — arbitrary host paths and tools |
| CI/CD runners | Yes — arbitrary pipelines |
| Image editors, media players, file managers, network tools | No — strict + interfaces is sufficient |

**On an `ubuntu-core` target, classic is not an option.** Classic snaps don't run on
Ubuntu Core, and the contract schema rejects the combination. Record `strict` and cover
the app's needs with interfaces. If that isn't possible, say so in `notes[]` and in the
report instead of offering classic.

### If classic confinement appears necessary

Before recording `"confinement": "classic"` in the output, **stop and ask the user**
whether they want to proceed with classic confinement. Frame the question with these
caveats:

> ⚠️ **Classic confinement has significant restrictions:**
>
> 1. **Snap Store approval required** — Classic snaps must be manually reviewed and
>    approved by the Snap Store team before they can be distributed. This process takes
>    on average **3–5 business days** and approval is not guaranteed.
>    See: https://documentation.ubuntu.com/snapcraft/latest/how-to/crafting/enable-classic-confinement/#request-classic-confinement-on-the-snap-store
>
> 2. **Not supported on Ubuntu Core** — Classic confinement is incompatible with Ubuntu
>    Core devices (e.g. IoT/embedded targets). If this snap may ever run on Ubuntu Core,
>    classic confinement is not a viable option.
>    See: https://forum.snapcraft.io/t/building-classic-snap-on-ubuntu-core/4243
>
> **Recommendation:** Use `strict` confinement with the appropriate interfaces where
> possible. Would you like to proceed with classic confinement, or continue with strict?

If the user chooses **strict**, record `"confinement": "strict"` and continue with
interface mapping (Step 4) to cover the app's requirements.

If the user explicitly confirms **classic**, record `"confinement": "classic"` and add
both caveats above to `notes`.

Set `grade: stable` for production-ready apps, `devel` for work-in-progress.

---

## Step 3: Select Plugin

**Policy: use the language plugin when the build is standard; otherwise use `nil`.**

1. **Find the matching language plugin** for the build system (checklist §2 table: `go`,
   `rust`, `python`/`uv`/`poetry`, `npm`, `cmake`, `meson`, `make`, `autotools`, …).
2. **Use it when the project builds the ecosystem's standard way and the plugin's default
   build step can stay.** Two things still count as keeping it:
   - plugin keys in `build.plugin_config` (for example `go-buildtags`, `cmake-parameters`)
   - extra steps **after** the default build (generating completions, fetching assets,
     compiling grammars), recorded in `build.override_build_extra`. snapcraft-author emits
     an `override-build` that runs `craftctl default` first and then those steps.
3. **Use `nil` when the recipe would fight the plugin.** Any one of these is enough:
   - the `override-build` would have to **replace** the plugin's build rather than run
     after it
   - the toolchain must come from somewhere the plugin doesn't take it from (a vendored or
     pinned compiler the Makefile downloads, a version the plugin can't select)
   - most installed files would need moving to a different layout after the plugin installs
   - several build systems run in the one part

   With `nil`, put the **whole** build in `build.override_build_extra`, installing into
   `$CRAFT_PART_INSTALL`. (`craftctl default` does nothing under `nil`.)
4. **Use `dump`** only for prebuilt binaries or files that need no build step (scripts,
   assets).
5. **Check the plugin exists for the base:** `snapcraft plugins --base <snap.base>` (snapcraft 9 renamed `list-plugins`).
   If it isn't listed, use `nil` and say so in the reason.
6. **Supply the toolchain the plugin expects.** Some plugins install nothing themselves
   and fail if the tool is missing (craft-parts plugin docs):

   | Plugin | Record |
   |---|---|
   | `go` | `build.build_snaps: ["go/latest/stable"]` (newer Go builds older `go.mod` versions), or the `go/<x.y>/stable` track if the project pins a toolchain |
   | `meson` | `meson` and `ninja-build` in `build.build_packages` |
   | `dotnet` | the `dotnet-sdk` snap in `build.build_snaps` |
   | `maven`, `gradle` | a JDK (`openjdk-<n>-jdk-headless`) in `build.build_packages`, plus `maven`/`gradle` unless the project ships its wrapper (`mvnw`, `gradlew`) |
   | `npm` | `npm-include-node: true` and `npm-node-version` in `build.plugin_config`, or Node from another source |

   `rust`, `make`, `autotools`, `cmake` and the Python plugins bring what they need.
7. **Carry the upstream build's flags.** When upstream's build passes something the
   plugin's default build doesn't (a Makefile's `-ldflags -X main.version=…`, a feature
   flag, a `CGO_ENABLED=0`), record it in `build.build_environment` as the plugin's own
   variable, for example `{"GOFLAGS": "-ldflags=-X=main.version=$SNAPCRAFT_PROJECT_VERSION"}`.
   snapcraft exports the project version as `$SNAPCRAFT_PROJECT_VERSION` before the part's
   environment, so the version stays in one place. Name the upstream source in `notes[]`.

**Always record `build.plugin_reason`**: the plugin, then the fact that decided it.
- "go plugin: standard module layout, plain go build"
- "rust plugin: standard cargo build; completions generated after it"
- "nil: the Makefile downloads a pinned Go toolchain; the go plugin's build step would be
  replaced"
- "dump: prebuilt release binaries"

Don't choose `nil` because it feels more explicit, and don't choose a plugin just because
its build file is present. The question is whether the plugin's default build stays.

**Ship the licenses of compiled-in dependencies.** Debian packages bring their own
`usr/share/doc/*/copyright`, but Go and Rust binaries and bundled JavaScript (one minified
bundle, no `node_modules` shipped) compile their dependencies in, so those licenses
would be missing from the snap. Append a step to `build.override_build_extra` that writes
them to `$CRAFT_PART_INSTALL/usr/share/doc/<snap-name>/`, and say so in `notes[]`:

| Build | Step (confirm the tool's current usage before relying on it) |
|---|---|
| Go | `install -Dm644 LICENSE "$CRAFT_PART_INSTALL/usr/share/doc/<snap-name>/LICENSE"` (the project's own license file), then `go run github.com/google/go-licenses/v2@v2.0.1 save ./... --ignore <module path from go.mod> --save_path="$CRAFT_PART_INSTALL/usr/share/doc/<snap-name>/third-party"`. The `--ignore` skips the project's own module, whose license is shipped directly: go-licenses fails the build on license text it can't classify. Keep that failure for third-party modules: a dependency whose license can't be identified needs a person to look at it |
| Rust | `cargo install --locked --features cli cargo-about --root "$CRAFT_PART_BUILD/.tools"`, then `PATH="$CRAFT_PART_BUILD/.tools/bin:$PATH" cargo about init` (only if `about.toml` is absent) and `… cargo about generate about.hbs > "$CRAFT_PART_INSTALL/usr/share/doc/<snap-name>/third-party-licenses.html"` |
| Bundled JS | `npx --yes license-checker --production --csv --out "$CRAFT_PART_INSTALL/usr/share/doc/<snap-name>/third-party-licenses.csv"` (unmaintained since 2024; prefer the bundler's own license plugin if the project has one) |

Skip it when the dependencies ship as separate files that carry their own licenses
(`node_modules`, Python site-packages, Debian packages).

---

## Step 4: Map Interfaces

For each system resource identified in Step 1, find the corresponding snap interface.
Consult `references/snap-interfaces-catalog.md`.

**Device agents.** If the app manages other snaps or the device (installs or refreshes
snaps, applies fleet configuration, reads the model or serial, schedules updates), read
`references/device-agents.md` first. Prefer `snapctl` and the narrowest interface. Record
`snapd-control` only when the app must drive the snapd API, and add a `notes[]` entry
saying it needs a Store grant before the snap can even be installed.

**Hard integrations.** For audio, printing, Bluetooth, NetworkManager/ModemManager or
desktop integration, read `references/runtime-integration.md`: the interface alone isn't
enough (stage the client libraries; on Ubuntu Core another snap must provide the slot).

For each interface record:
- The interface name
- Which app(s) require it
- Whether it auto-connects (AC) or requires a manual `snap connect` (MC)
- The detection reason (one sentence)

### Extensions and graphics depend on the target OS

Record extensions per app in `apps[].extensions` (omit it, or use `[]`, for none).
snapcraft-author renders exactly what you list and never adds one.

**`ubuntu` target (desktop or server):**
- For a GUI app, list the desktop extension that matches its toolkit and the chosen base:
  `gnome` for GTK, `kde-neon-6` for Qt6, `kde-neon` for Qt5 (check checklist §5 for the
  base each one supports).
- If no extension supports that toolkit on the chosen base, stage the toolkit libraries in
  `build.stage_packages` instead. Record in `notes[]` that no matching extension exists.
  Never fall back to an extension built for another base.
- Interfaces as usual (`wayland`, `x11`, `opengl`, `desktop`, …).

**`ubuntu-core` target:**
- **No desktop extensions** (`gnome`, `kde-neon`, `kde-neon-6`, …). The only extension
  allowed is `gpu`, and the schema rejects any other.
- Stage toolkit libraries in `build.stage_packages`.
- **A graphical app follows `references/ubuntu-core-graphics.md`** (built from
  `canonical/iot-example-graphical-snap`):
  - `extensions: ["gpu"]` and plugs `opengl` and `wayland`. Never `opengl` alone.
  - A command app plus a service app named `daemon`, both running the same command. This
    is the pattern's own exception to the app-type rule in checklist §4a.
  - The `daemon` boolean snap option (`source: "snapctl"`, default `null`, because the
    install hook decides it from the device), with `install` and `configure` in `hooks`.
  - The toolkit's stage packages, environment and layouts from the reference's toolkit
    table.
  - In `notes[]`, name the example branch you followed (for example
    `26/main + 26/GTK3-mastermind`).
- If the reference has no example for the chosen base, record that in `notes[]` and don't
  invent plug names.

---

## Step 5: Determine Hooks

Consult `references/snap-hooks-reference.md`. Add a hook to the list **only** when the
app has a genuine lifecycle requirement:

- `install` — first-run directory creation, initial config, default values
- `configure` — validate and apply `snap set` changes. **Required whenever the snap has
  any snap option**: snapd rejects every `snap set` on a snap without a `configure` hook
  (`snap "<name>" has no "configure" hook`), even when the app reads the option itself.
- `connect-plug-*` / `disconnect-plug-*` — react to interface connect/disconnect
- `pre-refresh` / `post-refresh` — state migration around updates

**Snap options.** Search the whole repository (including wrapper scripts and sourced
helpers) for `snapctl get`, and note any option your plan seeds with `snapctl set`. Record
each such option once in top-level `config_options[]` (see Step 6). Whenever
`config_options[]` is non-empty:

- list `configure` in `hooks` — the pipeline's contract schema rejects an analysis that doesn't
- list `install` when any option has a non-null `default`, so the install hook can seed it

---

## Step 6: Write snap-analysis.json

Write the file to the project-scoped `/tmp` path (`/tmp/snap-analysis-$(basename "$PWD").json`),
**not** the project root. Use this exact schema:

```json
{
  "schema_version": "1.6",
  "project": {
    "name": "<snap-name>",
    "version": "<version>",
    "summary": "<one-line summary, max 78 chars>",
    "description": "<multi-line description>",
    "license": "<SPDX identifier or null>",
    "grade": "stable | devel"
  },
  "snap": {
    "base": "<core22 | core24 | core26, from Step 1b>",
    "base_reason": "<where the base came from>",
    "target_os": "ubuntu | ubuntu-core",
    "target_os_reason": "<the evidence, or that the user chose it>",
    "confinement": "strict | classic",
    "classic_reason": "<explanation or null>"
  },
  "build": {
    "plugin": "<plugin name>",
    "plugin_reason": "<plugin: the fact that decided it>",
    "plugin_config": {},
    "build_packages": [],
    "build_snaps": [],
    "build_environment": {},
    "stage_packages": [],
    "override_build_extra": null
  },
  "apps": [
    {
      "name": "<app-name>",
      "command": "<path/to/binary>",
      "daemon": null,
      "plugs": ["<interface-name>"],
      "environment": {},
      "extensions": [],
      "service": { "<snapcraft service key>": "<value from the upstream unit>" }
    }
  ],
  "hooks": ["<hook-name>"],
  "config_options": [
    {
      "key": "<snap option key, e.g. daemon.port>",
      "source": "snapctl",
      "type": "port | enum | integer | boolean | path | string",
      "allowed_values": [],
      "default": "<default value as a string, or null>",
      "restart_required": true
    }
  ],
  "layouts": {
    "<snap-path>": { "bind": "<snap-variable-path>" }
  },
  "interfaces": [
    {
      "name": "<interface-name>",
      "apps": ["<app-name>"],
      "auto_connected": true,
      "reason": "<one sentence>"
    }
  ],
  "notes": ["<any packaging caveat or assumption worth flagging>"],
  "target_arch": null
}
```

**Field rules:**
- `apps[].daemon`: `null` for command apps; `"simple"`, `"forking"`, or `"notify"` for service
  apps. Follow checklist §4a: a command app by default, a service app only for a real
  signal. When both apply, name the command app after the binary and the service app
  `daemon`
- `apps[].service`: service apps only, and only the keys an upstream unit, timer, socket
  or documented behavior states (checklist §4b table). Omit it when upstream states none,
  so snapd's defaults apply. Name the source in `notes[]`
- `apps[].command` for a command app: the binary, or a wrapper that ends in
  `exec "$SNAP/<path>/<binary>" "$@"`. Never hardcode a path or flag the user chooses per
  run; describe any wrapper in `notes[]`. A service app's `command` is different: it copies
  the upstream unit's `ExecStart`, flags included
- `apps[].plugs`: declare `home` / `removable-media` only on apps that can reach
  user-chosen paths
- `apps[].plugs`: list only interface names, not full plug definitions
- `build.plugin_reason`: always set (Step 3)
- `build.override_build_extra`: steps after the plugin's default build, or, with `nil`, the
  whole build
- `build.plugin_config`: plugin-specific keys (e.g. `{"go-importpath": "..."}` for the go plugin)
- `build.build_snaps`: build-time snaps, mainly the toolchain the plugin expects (Step 3, item 6). Prefer `build_packages` for anything else
- `build.build_environment`: variables for the part's build (Step 3, item 7); values may reference `$SNAPCRAFT_PROJECT_VERSION`
- `layouts`: only include when the app hardcodes paths outside of snap-writable locations
- `hooks`: empty array `[]` when no hooks are needed; must contain `configure` whenever
  `config_options` is non-empty
- `config_options`: one entry per snap option (omit the field, or use `[]`, when there are
  none). `source` is `"snapctl"` when the app or its wrapper reads the option with
  `snapctl get`. `type` drives the validation the `configure` hook generates: use `boolean`
  for on/off flags that accept only `true`/`false`, `enum` with `allowed_values` for a fixed
  set of values, and `string` only for free-form text. `restart_required` is `true` when a
  running daemon reads the option only at startup, so the hook must restart it
- `notes`: include classic-confinement store-review warning if applicable; include any
  assumption that snapcraft-author cannot verify without reading the source
- `target_arch`: `null` means build for the host architecture (the default — leave it `null`
  unless a non-host architecture was explicitly requested). When the caller
  (`snap-builder`'s Phase 0.1a) provides a target architecture, or the user names one
  directly, record it as one of `amd64`/`arm64`/`armhf`/`i386`/`ppc64el`/`s390x`/`riscv64`
- `snap.base`, `snap.base_reason`, `snap.target_os`, `snap.target_os_reason`: always set,
  from Step 1b. Never set a `build-base` (the analysis has no such field, and snapcraft
  only accepts one with `base: bare`)
- `apps[].extensions`: from Step 4. On `ubuntu-core`, only `gpu`
- `schema_version`: always `"1.6"`, whichever optional fields are populated

Before reporting, check:
- `snap.base` and `snap.target_os` are set, each with a reason;
- on `ubuntu-core`: confinement is `strict`, no app lists an extension other than `gpu`,
  every graphical app follows `references/ubuntu-core-graphics.md`, nothing breaks
  `references/ubuntu-core-rules.md`, every manual-connect interface is listed in
  `notes[]` as needing a gadget `connections:` entry or a Store grant, every slot another
  snap must provide is named in `notes[]` (`references/runtime-integration.md`), and no
  app plugs `x11` or `desktop`;
- if `config_options` is non-empty, `hooks` contains `configure`;
- every snap option is read by the upstream code or by the wrapper of a justified service
  app, never invented for a plain command;
- `notes[]` records upstream's main usage, and a service-only snap records why it has no
  command app.

---

## Step 7: Report

After writing the analysis file, summarize in the chat (state the full `/tmp` path so the
user and the `snapcraft-author` skill know where it is):

- **Base** and **target OS**, each with its reason. Say plainly when the base is the
  default and not detected
- **Language / plugin** chosen, with `build.plugin_reason`
- **Extensions** per app, or "none" (and why, on `ubuntu-core`)
- **Apps** — each app's type (command or service) and the upstream usage or service
  signal behind it, plus any `service` settings and the unit they came from
- **Confinement** chosen and why (especially if classic)
- **Interfaces** listed — which auto-connect and which require `snap connect`
- **Hooks** identified and why
- **Snap options** — each key with its type and default
- **Layouts** required and why
- Any open questions or assumptions recorded in `notes`

Do **not** generate `snapcraft.yaml` or any other snap artifact — that is the
`snapcraft-author` skill's responsibility.

---

## Resources

| File | Purpose |
|---|---|
| `references/analysis-checklist.md` | Systematic checklist for scanning a codebase |
| `references/snap-interfaces-catalog.md` | Maps system resources to snap interface names, AC/MC status |
| `references/snap-hooks-reference.md` | Reference for snap lifecycle hooks |
| `references/ubuntu-core-rules.md` | What a snap must not do on Ubuntu Core, and what to do instead (read only for `ubuntu-core`; shared copy with snapcraft-author) |
| `references/runtime-integration.md` | Audio, printing, Bluetooth, networking, desktop: libraries to stage and who provides the slot on Ubuntu Core |
| `references/device-agents.md` | Snaps that manage other snaps or the device: snapctl first, `snapd-control` and its Store grant, narrower interfaces |
| `references/ubuntu-core-graphics.md` | Graphical apps on Ubuntu Core: the iot-example-graphical-snap pattern per base and toolkit (shared copy with snapcraft-author) |
