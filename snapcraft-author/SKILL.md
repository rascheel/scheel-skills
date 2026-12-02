---
name: snapcraft-author
description: >
  Pipeline stage, normally run by snap-builder; to package an app, use
  snap-builder. Turns snap-analysis.json into snapcraft.yaml, hooks and SNAP_PACKAGING.md,
  builds the snap, and patches it from snap-validation-results.json. WHEN: regenerate
  snapcraft.yaml from snap-analysis.json, apply validation results to snapcraft.yaml.
license: "Apache-2.0"
metadata:
  author: "Canonical"
  version: "2.8.1"
  summary: "Reads snap-analysis.json and generates snapcraft.yaml, hooks, and a packaging guide, then builds the snap; renders OCI recipes when the analysis has an oci key."
  tags:
    - snap
    - snapcraft
    - packaging
    - canonical
    - linux
    - ubuntu-core
---

# Snapcraft Author

## Overview

Reads `snap-analysis.json` (written by the `snap-analyzer` **or** `snap-oci-analyzer`
skill) and produces:
- `snap/snapcraft.yaml` — the snap manifest, on the base the analysis records
- `snap/hooks/<hook>` — lifecycle hooks (only those listed in the analysis)
- `SNAP_PACKAGING.md` — build instructions, interface connection commands, and testing guide

> **This skill is the *only* writer of `snap/snapcraft.yaml`** in the pipeline. Both
> analyzers emit *facts*; the validator only *reports*. Initial rendering and top-level
> structures such as `platforms:`, `hooks:`, `slots:`, and named top-level `plugs:` are
> written here; supported incremental app plugs, layouts, and part overrides use
> `scripts/patch_snapcraft.py` (see Step 2.4). **Never write to a container `rootfs/`
> directly**; a change the image needs is encoded as an `override-build:`/`override-prime:`
> step, never applied to the source tree.

> **Two input shapes, one contract.** If `snap-analysis.json` has an `oci` key it came
> from `snap-oci-analyzer` (a container image) — take the **OCI rendering path** (Step 2a,
> OCI variant). Otherwise it came from `snap-analyzer` (source code) — take the original
> path unchanged. Schema `1.0` (no `oci` key) and `1.1` without an `oci` key both behave
> exactly as before.

> **Locating the analysis file:** `snap-analyzer` writes it to a project-scoped `/tmp`
> path. Resolve it in this order and use the first that exists:
>
> ```bash
> ANALYSIS_FILE="/tmp/snap-analysis-$(basename "$PWD").json"
> [ -f "$ANALYSIS_FILE" ] || ANALYSIS_FILE="./snap-analysis.json"   # legacy fallback
> ```
>
> If neither exists, stop and instruct the user to run the `snap-analyzer` skill first.

## Workflow

> **Patch mode:** If `snap-validation-results.json` is present in the project root with
> `"clean": false`, skip to **Step 2b** — patch `snap/snapcraft.yaml` based on the results
> (denials and devmode findings for any snap; reproducibility findings in OCI mode) and then
> rebuild. Steps 1 and 2a are only needed for the initial packaging run.

### Step 1: Read snap-analysis.json

Read the analysis file from `$ANALYSIS_FILE` (resolved as in the Overview: the
project-scoped `/tmp` path, or the legacy `./snap-analysis.json` fallback). All decisions
about language, plugin, confinement, interfaces, hooks, and layouts come from this file —
do not re-inspect the source code. The fields are:

| Field | Meaning |
|---|---|
| `schema_version` | `"1.0"`, `"1.1"` (may carry an `oci` block), `"1.2"` (may carry a top-level `target_arch`), `"1.3"` (may carry a top-level `config_options`), or `"1.4"` (may carry `snap.base_reason`, `snap.target_os`, `snap.target_os_reason` and `apps[].extensions`), or `"1.5"` (may carry `build.plugin_reason`), or `"1.6"` (may carry `apps[].service`) |
| `project.*` | Snap name, version, summary, description, license, grade |
| `snap.base` | The base to render, as-is. Source analyses choose it (existing manifest → project evidence → `core26`); in OCI mode it mirrors the scaffold's own `base:` (currently `core26`), which is preserved — if the two ever differ, the scaffold wins |
| `snap.base_reason` | Why that base: surface it in the report and SNAP_PACKAGING.md |
| `snap.target_os` | `ubuntu` or `ubuntu-core` (absent means `ubuntu`). On `ubuntu-core`, graphical apps follow `references/ubuntu-core-graphics.md` |
| `snap.confinement` | `strict` or `classic` |
| `build.plugin` | Snapcraft plugin to use (`dump` for OCI, with a local `rootfs/` source). Render it exactly; never switch it |
| `build.plugin_reason` | Why that plugin: surface it in the report |
| `build.plugin_config` | Plugin-specific keys to merge into the `parts` entry |
| `build.build_packages` / `build.stage_packages` | Dependency lists |
| `build.build_snaps` | `build-snaps:` on the part (usually the plugin's toolchain, such as `go/latest/stable`) |
| `build.build_environment` | `build-environment:` on the part, one `- KEY: "value"` entry per key, values verbatim (`$SNAPCRAFT_PROJECT_VERSION` expands at build time) |
| `build.override_build_extra` | Extra shell commands to append after `craftctl default` (null if none) |
| `apps[]` | Each app/daemon: name, command, daemon type, plugs, environment, extensions, and for services `service` (snapcraft service keys, rendered as-is) |
| `hooks[]` | Hook names to generate |
| `layouts` | Path remapping entries |
| `interfaces[].auto_connected` | Drives whether a `snap connect` command appears in SNAP_PACKAGING.md |
| `notes[]` | Caveats to surface in the chat summary and SNAP_PACKAGING.md |
| `target_arch` (top-level, general path) | Non-null triggers a `platforms:` stanza — same rendering as `oci.target_arch` below, mutually exclusive with it |
| `config_options[]` (top-level, general path) | Source-mode `configure`/`install` hook bodies and the `snap set` keys in SNAP_PACKAGING.md (see "Source-mode snap options" below) |

**OCI-mode detection:** if the top-level `oci` key is present, this analysis describes a
container image; switch Step 2a into **OCI rendering mode** and read these additional
fields (all produced by `snap-oci-analyzer`):

| `oci.*` field | Consumed for |
|---|---|
| `docker_to_snap_snapcraft_path` | Scaffold manifest to refine in place (Step 2a start point) |
| `rootfs_path` | The `dump`-plugin `source:` (already in `build.plugin_config`) |
| `target_arch` | The `platforms:` stanza |
| `merged_usr`, `glibc_compat` | `command:` path selection + RPATH mitigation |
| `system_usernames` | `system-usernames:` stanza + wrapper privilege-drop |
| `overrides_needed[]` | `override-build:` / `override-prime:` steps |
| `content_interfaces[]` | `slots:` / `plugs:` content-interface blocks |
| `config_options[]` | `configure`/`install` hook bodies + config-file wiring |
| `entrypoint`, `working_dir`, `env`, `exposed_ports`, `volumes`, `user` | Context/cross-checks |
| `reproducibility_baseline` | Passed through untouched — the validator reads it |

All decisions about confinement, plugin choice, interfaces, and hooks have already been made
by the analyzer and recorded in `snap-analysis.json`. Do not second-guess them.

Consult `references/snapcraft-reference.md` for field syntax when translating the
analysis into YAML. `snap-validation-results.json`'s extended fields (`devmode_pass`,
`devmode_notes`, `reproducibility`, `diagnostics`) also feed Step 2b.

### Step 2a: Write Files to Disk (initial mode)

Write all files. Do not show drafts and ask for approval — write directly.

**`snap/snapcraft.yaml`**
Complete snap manifest. Use `assets/snapcraft.yaml.template` for structural reference.
Translate every field from `snap-analysis.json` — do not leave placeholder comments.

- If `build.override_build_extra` is non-null, emit an `override-build` that starts with
  `craftctl default` followed by the extra commands.
- Merge `build.plugin_config` keys directly into the part's YAML fields.
- Render `build.build_snaps` as `build-snaps:` and `build.build_environment` as
  `build-environment:`. Don't add a toolchain or build flag the analysis doesn't list; if
  the build fails because one is missing, report that the analysis should record it.
- Emit `apps[].environment` entries only when the environment map is non-empty.
- Copy every key in `apps[].service` onto that app exactly as recorded (they are
  snapcraft's own key names and values). Add no other service keys: absent means snapd's
  default. Command paths in `stop-command`, `reload-command` and `post-stop-command`
  are relative to `$SNAP`, like `command`.
- `base:` is `snap.base`, verbatim. Never add `build-base:` (snapcraft accepts it only with
  `base: bare`).
- Emit `extensions:` for an app exactly as `apps[].extensions` lists it, and omit the key
  when the list is absent or empty. **Never add an extension the analysis doesn't list**,
  even for a GUI app: the analyzer has already applied the target-OS rule (no desktop
  extensions on Ubuntu Core).
- **Ubuntu Core** (`snap.target_os: ubuntu-core`): read `references/ubuntu-core-rules.md`
  before writing hooks and wrappers. No hook or wrapper may create users, write host paths,
  install packages or touch host units, even when an upstream script does. Encode the
  change as the rules file says, or report it.
- **Ubuntu Core graphical apps** (`snap.target_os: ubuntu-core` and an app with the `gpu`
  extension or the `wayland` plug): build the manifest from
  `references/ubuntu-core-graphics.md` rather than the plain template. That means:
  - the `command-chain: [bin/wayland-launch]` on each app
  - the `setup` part, with `PLUGS` set to every plug the apps declare plus the base's
    `gpu-NN04` plug (`gpu-2404` on core24, `gpu-2604` on core26)
  - `wayland-launch` and `setup.sh` copied into `wayland-launch/bin/` in the project
  - the global `environment:` and the `layout:` binds, and for GTK apps the
    `gsettings+pixbuf+immodules` part
  - the `cleanup` part
  - `compression: lzo`
  - the `install`/`configure` hook bodies for the `daemon` option, from the reference
    rather than the generic hook templates

  Use the reference's variant for `snap.base`, which matters for package names and the
  glycin-loaders layout on core26.
- Package names in `build-packages` and `stage-packages` must exist in the Ubuntu release
  of `snap.base` (22.04 for core22, 24.04 for core24, 26.04 for core26). The analysis
  supplies them, but if a build fails on a missing package, check it for that release.
- If the top-level `target_arch` field is non-null, emit the same `platforms:` stanza
  documented for OCI mode below:
  ```yaml
  platforms:
    <target_arch>:
      build-on: [amd64, arm64]
      build-for: [<target_arch>]
  ```
  Omit `platforms:` entirely when `target_arch` is `null` (the common host-arch case) —
  snapcraft already defaults to the host architecture without it.

**`snap/hooks/<hook-name>`**
One shell script per hook named in `hooks[]`. Consult `references/snap-hooks-reference.md`
for the correct hook body for each type. Begin each with `#!/bin/bash` and `set -e`. Keep
hooks minimal — they run as root and must complete quickly.

**Source-mode snap options.** When the analysis has a non-empty top-level
`config_options[]`, render the `configure` hook from it (Pattern B in
`references/snap-hooks-reference.md`, or `assets/configure-hook-template.sh`):
- Read each option with `snapctl get <key>` and validate it by `type`, **only when the
  value is non-empty**: `port` → integer 1–65535 (no `>= 1024` floor: root daemons with
  `network-bind` can bind low ports), `integer` → digits, `boolean` →
  `true`/`false`, `enum` → one of `allowed_values`, `path`/`string` → no check. Exit
  non-zero with a message naming the key on a bad value, so `snap set` fails.
- If any option has `restart_required: true`, restart each daemon app, but only when
  `snapctl services "$SNAP_INSTANCE_NAME.<app>"` reports it `active` — snapd runs this
  hook during installation, before services start.
- For options with `source: "snapctl"`, write **no** config file: the app reads the value
  itself. Options with another `source` are wired as in OCI mode (config file, env file or
  CLI flag under `$SNAP_COMMON`).

When `install` is listed, the install hook seeds each option whose `default` is non-null,
only if the key is unset: `[ -n "$(snapctl get <key>)" ] || snapctl set <key>=<default>`.
The analysis guarantees `configure` is listed whenever `config_options[]` is non-empty.

**`SNAP_PACKAGING.md`**
Include:
1. Prerequisites (snapcraft install, LXD or Multipass setup)
2. Build command (`export SNAPCRAFT_BUILD_INFO=1 && snapcraft pack` from the project root)
3. Install in devmode for first test: `sudo snap install --devmode *.snap`
4. List every interface where `auto_connected: false` with the exact `snap connect` command
5. How to install with real confinement once manual devmode testing passes: `sudo snap install --dangerous *.snap`
6. How to submit to the Snap Store (optional, if the app looks store-ready)
7. Common troubleshooting: denials via `sudo snappy-debug` (`snap install snappy-debug`), and `snap run --shell`, `snap run --strace` (`snap install strace-static`) and `snap changes` for failures without a denial
8. Any items from `notes[]` in `snap-analysis.json` that the user should be aware of
9. If `target_arch` is non-null, note the target architecture and that the `platforms:`
   stanza already pins it — no `--build-for` flag is needed on `snapcraft pack`
10. For every snap option (top-level `config_options[]` or `oci.config_options[]`), a
    `snap set <snap> <key>=<value>` example with its type, default and allowed values, and
    whether changing it restarts a daemon
11. The base and why it was chosen (`snap.base_reason`). For an `ubuntu-core` graphical
    snap, add these steps:
    - install Ubuntu Frame (`sudo snap install ubuntu-frame`)
    - connect the plugs with `/snap/<snap>/current/bin/setup.sh`
    - turn the service on or off with `snap set <snap> daemon=true|false`
    - note that validation ran in an LXD container, not on an Ubuntu Core device

### Step 2a (OCI variant): OCI rendering mode

Take this path **instead of** the initial-mode Step 2a above when `snap-analysis.json`
has an `oci` key. Everything else about the pipeline (Step 3 build, Step 4 report) is
unchanged. The read-only-`rootfs/` rule from the Overview applies throughout: encode every
image change as an override step; never edit the source tree.

**1. Start from the `docker-to-snap` scaffold, not the blank template.** Read
`oci.docker_to_snap_snapcraft_path` and refine that file in place — it already encodes real
generated machinery (the wrapper script, `build_scripts/` wiring, a `/etc/hosts` install
hook) that would be costly to regenerate from facts. Do not start from
`assets/snapcraft.yaml.template` in OCI mode. Preserve the scaffold's `base:` (currently
`core26`) as-is — do **not** change it to any other base. The analysis's `snap.base` records the same
value; if they ever differ (e.g. a re-run `docker-to-snap`), keep the scaffold's.

**2. Adopt the scaffold's `platforms:` stanza — do not regenerate it.**
`docker-to-snap` already bakes the target architecture into the recipe from normalized
OCI metadata, as a single-entry stanza in this canonical contract shape:

```yaml
platforms:
  <target_arch>:
    build-on: [amd64, arm64]
    build-for: [<target_arch>]
```

Read the scaffold's `platforms:` and keep it; verify its entry key and `build-for`
value equal `oci.target_arch`. Only if the stanza is absent or unparseable (a
scaffold from an older `docker-to-snap`) generate it from `oci.target_arch`, in the
same canonical shape. Either way the build targets exactly one architecture (a
single container image is not multi-arch), and no `--build-for` flag is needed on
`snapcraft pack`.

**3. Render `system-usernames:` + privilege drop** from `oci.system_usernames` (when
`needed`). Add the stanza (`system-usernames: {_daemon_: shared}`) and apply the wrapper
privilege-drop for the recorded `method` (env-var/CLI-flag set to `_daemon_`, the config
directive in `details` rewritten to `_daemon_` by a `config_edit` override for
`config_file`, a `setpriv` wrapper, or none for `getpwnam_hardcoded`). See `references/system-usernames-guide.md`
(rendering sections).

**4. Render `override-build:` / `override-prime:` steps** from `oci.overrides_needed[]`.
Translate each structured fact (`kind`, `target_path`, `phase`) into the concrete command
idiom using `references/override-steps-guide.md`. Apply them with `patch_snapcraft.py`
(`--override-build` / `--override-prime`, see Step 2.4). For >~3 mutations or reusable
sets, extract scripts into a `patch_scripts/` folder and call them from the override; clean
the affected part before rebuilding when a part-run script changes. **Never write to
`rootfs/`.**

**5. Render `slots:` / `plugs:` content-interface blocks** from `oci.content_interfaces[]`
using `references/content-interface-guide.md` — provider declares a `content` slot exposing
`$SNAP_COMMON/<subpath>`; consumer declares a matching `content` plug with `target:
$SNAP_COMMON/<subpath>`. Honor the **double-bind rule**: do not add a `layout:` for the same
path a content plug's `target` resolves to. Set `default-provider` only when the provider snap is
published in the Store; while it's built locally, leave it out (snapcraft would try to
install it at build time) and document the manual `snap connect`.

**6. Render `configure`/`install` hook bodies** from `oci.config_options[]` per the "OCI
operator-configuration hook bodies" section of `references/snap-hooks-reference.md` (built
from `assets/configure-hook-template.sh` and `assets/install-hook-additions.sh`). **Extend**
— never replace — the `docker-to-snap`-generated install hook, but put the additions
**before** its `/etc/hosts` block: that block ends with `exit 0` when `network-control`
isn't connected, so anything appended after it never runs. Keep the generated hooks'
own error handling; don't add `set -e` to them. Add
`snapctl restart` only for daemon apps. Merge (don't replace) the generated `hooks:`
stanza. Because hooks live outside the parts system, changing them requires
`snapcraft clean --use-lxd` before the next build.

**7. Apply glibc / merged-`/usr` mitigation** from `oci.glibc_compat` / `oci.merged_usr`:
select the `command:` path (`usr/bin/…` when merged, else `bin/library_wrapper.sh`); when
`glibc_compat.mitigation == "rpath_embed"`, add an `override-build` step that invokes the
scaffold's `build_scripts/embed_rpath.sh` (generated by `docker-to-snap`, **not** shipped by
this skill — never copy it, only wire the call). **Never add `LD_LIBRARY_PATH`** to
`environment:` for a glibc mismatch — use RPATH embedding.

Then write `SNAP_PACKAGING.md` as in initial mode, additionally documenting: the target
architecture, content interfaces to connect, and
store-review-only interfaces the validator flags.

### Step 2b: Patch snapcraft.yaml (patch mode)

Read `snap-validation-results.json` and branch on the *kind* of remediation. Use
`scripts/patch_snapcraft.py` for supported app plugs, layouts, and part overrides (Step
2.4); render required top-level structures directly as part of snapcraft-author's manifest
work.

**Validation diagnostics:** (A devmode crash has no diagnostic; it is case (c) below.) If
`diagnostics[]` is non-empty, do not mutate the manifest
or rebuild. Report each diagnostic and stop so the caller can resolve the failure (for
example, build the missing `.snap` artifact) before validation is retried. This includes
`config-set-failed` (snapd rejected `snap set`, for example because the snap has no
`configure` hook): hooks come from the analysis, so don't add or rewrite one here — report
snapd's error and stop.

**(a) Denial → plug** (base case, all modes). For each entry in `denials[]` whose
`disposition` is `fix` (or absent); leave `expected` and `investigate` denials alone, since
no plug is needed or indicated for them:
- Add `interface_suggestion` to `apps.<app>.plugs` (idempotent — never duplicate):
  `patch_snapcraft.py --app <app> --plugs <interface_suggestion>`. When several apps need
  the same plug, repeat `--app` in one run (`--app a --app b`), so the `.bak` is the
  pre-patch file.

**(b) Denial → layout** (when the denial is a hardcoded path, not a capability). Add a
`layout:` entry binding the path into `$SNAP`/`$SNAP_COMMON`, validated against
`patch_snapcraft.py`'s built-in layout constraints: `patch_snapcraft.py --layout /hardcoded/path
'$SNAP/hardcoded/path'`. (Representable in the schema already; now an explicit Step-2b
action.)

**(c) `devmode_pass: false` → build-correctness fix.** Can arise for any snap, OCI or
source-built. This is **not** a confinement denial — do not touch plugs/layouts. Consume
`devmode_notes[]` and fix the recipe at its root cause: for OCI-derived snaps this is
typically the interpreter-patching `override-build`, the `command:` path, or RPATH
embedding (see `references/glibc-compat-guide.md` / `override-steps-guide.md`, OCI mode);
for source-built snaps it's more often a wrong `command:` path, a missing install step, or
a build-system misconfiguration — trace the crash evidence in `devmode_notes[]` back to the
part/app definition that produced it. A Docker habit that breaks under snapd's service
unit is also a root cause here, for example logging to `/dev/stdout`/`/dev/stderr` (see
`override-steps-guide.md`, "Docker idioms that break under snapd"). If the cause is an
override the analysis asked for, replace it and say in the report that the analysis
should record the corrected fact.

**(d) `reproducibility.diffs[]` → override additions** (OCI mode). Each diff entry
(`added`/`removed`/`modified`) becomes an `oci.overrides_needed`-shaped fix rendered exactly
like Step 2a variant #4: map the delta to a deterministic `override-build`/`override-prime`
command via `references/override-steps-guide.md` and apply with `patch_snapcraft.py`.

After patching, proceed directly to **Step 3** to rebuild.

### Step 2.4: `patch_snapcraft.py` — the incremental patcher

`scripts/patch_snapcraft.py` is snapcraft-author's **only** tool for mutating
supported incremental `apps`, `layout`, and `parts` entries in Step 2b. It is idempotent
(skips plugs/layouts/override-commands already present), `--dry-run`-capable, and writes
a `snapcraft.yaml.bak` before saving. Review it with `diff`, then delete it: it sits in
`snap/` and shouldn't be committed. It does not render initial manifests or named
top-level structures such as `platforms`, `hooks`, `slots`, `plugs`, and
`system-usernames`. Always dry-run first, then apply:

```bash
# Plugs + layouts (dry run, then drop --dry-run to apply)
python3 <skill-dir>/scripts/patch_snapcraft.py \
  --snapcraft snap/snapcraft.yaml --app <app> \
  --plugs network network-bind \
  --layout /var/lib/<app> '$SNAP_COMMON/<app>' --dry-run

# Override steps on a part
python3 <skill-dir>/scripts/patch_snapcraft.py \
  --snapcraft snap/snapcraft.yaml --part <part> \
  --override-build "patchelf --set-interpreter /snap/<snap>/current/lib64/ld-linux-x86-64.so.2 \$CRAFT_PART_INSTALL/usr/bin/<app>" \
  --override-build "chmod 755 \$CRAFT_PART_INSTALL/usr/bin/<app>"
```

Exit codes: `1` file not found · `2` app not found · `3` YAML parse error · `4` no
`--plugs`/`--layout`/`--override-build`/`--override-prime` given · `5` `--part` not found ·
`6` `--override-*` without `--part`. Edit the YAML directly only for what the script
cannot express: the initial render (Step 2a), the top-level structures above, and
root-cause fixes to `command:` paths or part definitions (Step 2b (c), Step 3). App plugs,
layouts, and override-command additions always go through the script.

### Step 3: Build and Verify

Run `snapcraft pack` from the project root and iterate until the build succeeds, up to **3 attempts**.

**Never change the plugin while fixing a build.** If the build fails because the plugin's
default build step can't work for this project (it needs a toolchain, flags or layout the
plugin can't provide), don't rewrite the part as `nil`. Stop and report that the analysis
should move the part to `nil`, quoting the failing step. The analyzer owns that decision
and records its reason. Fixes that keep the plugin (a missing build package, a
`plugin_config` key, a step after `craftctl default`) are fine. Always set `SNAPCRAFT_BUILD_INFO=1` so build provenance metadata is embedded in the snap.

```bash
cd <project-root>
export SNAPCRAFT_BUILD_INFO=1
snapcraft pack 2>&1
```

**NEVER use `--destructive-mode`.** That flag builds directly on the host system, bypassing the LXD/Multipass container. It pollutes the host with build dependencies and produces artefacts that may not reproduce cleanly. Always let snapcraft use its default isolated build environment.

**If the build fails:**
1. Read the full error output carefully — snapcraft errors are usually precise about the cause.
2. Fix the issue in the relevant file (`snap/snapcraft.yaml`, a hook, or source).
3. Run `snapcraft pack` again. Repeat until the build produces a `.snap` file with no errors.

**If the error output alone isn't enough to diagnose the failure**, drop into the LXD
build instance instead of guessing: `snapcraft pack --shell-after` opens a shell after
the build steps run (inspect what actually landed in `$CRAFT_PART_INSTALL`);
`snapcraft pack --shell` opens one before they run (inspect the fetched sources/build
environment). Both work for any build, not just failures — use them whenever text
output leaves the cause ambiguous.

**When only an `override-build`/`override-prime` command or a hook script changed**,
clean just the affected part (`snapcraft clean <part> --use-lxd`) before rebuilding
instead of a full `snapcraft clean --use-lxd`. A full clean re-fetches every part's
sources and can still reuse a stale cached copy of a changed script if the part itself
isn't explicitly reset; a selective clean is faster and avoids that trap.

**Common failures and fixes:**

| Error | Fix |
|---|---|
| `cannot specify a core 'build-base' alongside a 'base'` | Remove `build-base`; it is only valid with `base: bare` |
| `layout "..." in an off-limits area` | The target is in a subtree snapd forbids (`/dev`, `/proc`, `/sys`, `/media`, `/run`, `/var/run`, `/tmp`, `/var/lib/snapd`, `/lib/firmware`, `/usr/lib/firmware`, `/lib/modules`, `/usr/lib/modules`, `/var/snap`, `/home`, `/boot`, `/lost+found`). Remove the layout and point the app at `$SNAP_COMMON`/`$SNAP_DATA` instead; for pidfiles under `/var/run`, pass `--pidfile $SNAP_DATA/...`. `/usr/lib`, `/usr/bin`, `/lib` and `/bin` are **not** off-limits |
| `layout "..." defines a new top-level directory "/x"` | The target's top-level directory isn't in the base (for example `/nix/store`, `/data/db`), at any depth. Point the app at `$SNAP_COMMON/<path>` or `$SNAP/<path>` |
| `layout "..." underneath prior layout item "..."` | Two layouts are nested. Keep the outer one, or lay out sibling paths instead |
| `layout "..." uses invalid bind mount source "...": must start with $SNAP, $SNAP_DATA or $SNAP_COMMON` | Change the source to one of those areas (`$SNAP_USER_DATA`, `$XDG_RUNTIME_DIR` and host paths are not allowed) |
| `layout "..." source "..." must exist and be a directory` (or `a file`) | Nothing primes the `$SNAP` source path, or it's the wrong kind. Stage it in a part, or switch between `bind` and `bind-file` |
| `cannot find package <pkg>` in stage-packages | Check the exact package name for the Ubuntu release of `snap.base` (22.04 for core22, 24.04 for core24, 26.04 for core26): `apt-cache search <name>` inside an LXD container of that release, or `packages.ubuntu.com`. Names shift between releases (for example `libgtk-3-0` → `libgtk-3-0t64`, `libgdk-pixbuf2.0-0` → `libgdk-pixbuf-2.0-0`) |
| Build tool not found (`autoreconf`, `cmake`, etc.) | Add the missing tool to `build-packages` |
| Binary not found at expected path after install | Check `make install` destination with `DESTDIR=/tmp/test make install && find /tmp/test` and adjust the `command:` path accordingly |

**Lint warnings** (do not block the build — the snap still packs):
- `title`, `contact`, `license`, `issues`, `source-code`, `website` are optional metadata; only add `license` when the app's license is unambiguous from the codebase.

### Step 4: Report

After the build succeeds, summarize in the chat:
- Files created and their locations
- Base and target OS, with the analysis's reasons
- Plugin choice with `build.plugin_reason`, and confinement level (sourced from `snap-analysis.json`)
- Extensions used, or none
- Interfaces that require manual `snap connect`
- Snap options and their `snap set` keys, if any
- Any notes from `snap-analysis.json` the user should act on

## Key Rules

- **Requires `snap-analysis.json`** (at `/tmp/snap-analysis-$(basename "$PWD").json`, or
  the legacy `./snap-analysis.json`) — run `snap-analyzer` (source) or `snap-oci-analyzer`
  (container) first if it is absent
- **This skill is the sole writer of `snap/snapcraft.yaml`.** Analyzers emit facts; the
  validator only reports. Use `scripts/patch_snapcraft.py` for supported incremental
  app plugs, layouts, and part overrides; render initial and named top-level structures
  directly.
- **Never write to a container `rootfs/`.** Encode every image change as an
  `override-build:`/`override-prime:` step so the recipe is self-contained and reproducible.
- **OCI mode** (analysis has an `oci` key): start from the `docker-to-snap` scaffold, adopt
  its `platforms:` stanza (generate one from `oci.target_arch` only if the scaffold lacks
  it), and render system-usernames / overrides / content interfaces / config hooks from the
  `oci.*` facts. Never use `LD_LIBRARY_PATH` for a glibc mismatch — use RPATH embedding via
  the generated `build_scripts/embed_rpath.sh`.
- **General path cross-compilation** (top-level `target_arch` non-null): add the same
  `platforms:` stanza, keyed on `target_arch` instead of `oci.target_arch` — otherwise
  identical rendering. Omit `platforms:` when `target_arch` is `null`.
- General path: set `base:` to `snap.base` exactly; do NOT set `build-base` (it is only valid with `base: bare`). OCI mode: preserve the scaffold's `base:` (currently `core26`)
- Render exactly the extensions the analysis lists — never add one. On `ubuntu-core` the analysis lists none except `gpu`, and graphical apps follow `references/ubuntu-core-graphics.md`
- Never use `devmode` in generated files — it is a testing-only aid
- Render every entry in `apps[]` with the type the analysis records (`daemon:` only on
  service apps); if it lists a command app and a service app, emit both
- A wrapper script for a command app (`daemon: null`) must end in
  `exec "$SNAP/<path>/<binary>" "$@"`, so arguments reach the binary, and must not hardcode
  a path or flag the user chooses per run
- For daemons: use `daemon: simple` (stays in foreground) or `daemon: forking` (calls fork/daemonizes)
- Layouts (`layout:`) are the right tool when an app hardcodes paths like `/etc/myapp` or `/var/lib/myapp`
- Stage packages go in `stage-packages` on the part; build-time-only packages go in `build-packages`
- **Prefer `build-packages`/`stage-packages` over `build-snaps`/`stage-snaps`**, except for what the analysis lists in `build.build_snaps` (a plugin's toolchain) — automatic CVE reporting works correctly only when dependencies come from `stage-packages` (combined with `SNAPCRAFT_BUILD_INFO=1`). Use `build-snaps`/`stage-snaps` only when a dependency is unavailable as a Debian package or must come from a specific snap (e.g., a snap SDK or a content-sharing snap provider)

## Resources

| File | Purpose |
|---|---|
| `assets/snapcraft.yaml.template` | Structural reference for the initial (non-OCI) manifest |
| `assets/configure-hook-template.sh` | Starter `snap/hooks/configure` with validation for common option types (OCI mode, and source-mode snap options) |
| `assets/install-hook-additions.sh` | Additions to merge into a `docker-to-snap` install hook for default config + initial keys (OCI mode) |
| `references/snapcraft-reference.md` | snapcraft.yaml field syntax for core22 / core24 / core26: parts, plugins, stage vs prime, extensions |
| `references/ubuntu-core-rules.md` | What a snap must not do on Ubuntu Core (read only for `ubuntu-core`; shared copy with snap-analyzer) |
| `references/ubuntu-core-graphics.md` | Graphical apps on Ubuntu Core: the iot-example-graphical-snap pattern per base and toolkit (shared copy with snap-analyzer) |
| `references/snap-hooks-reference.md` | Lifecycle hooks (including source-mode `configure` patterns) + OCI operator-configuration hook-body rendering |
| `references/snap-interfaces-catalog.md` | Interface names and AC/MC status |
| `references/override-steps-guide.md` | Map rootfs/prime mutations → `override-build`/`override-prime` (OCI mode) |
| `references/content-interface-guide.md` | Content slot/plug rendering + double-bind rule (OCI mode) |
| `references/glibc-compat-guide.md` | glibc / merged-`/usr` mitigation rendering, ELF-crash fixes (OCI mode) |
| `references/system-usernames-guide.md` | `system-usernames:` stanza + privilege-drop wrapper rendering (OCI mode) |
| `scripts/patch_snapcraft.py` | Idempotent patcher for incremental app plugs, layouts, and part override steps; top-level structures are edited directly |
