---
name: snap-validator
description: >
  Pipeline stage, normally run by snap-builder. Installs a built .snap in a
  clean LXD container, runs its apps and services, and records AppArmor/seccomp denials
  and other failures in snap-validation-results.json. Reports only; never edits
  snapcraft.yaml. WHEN: test a snap in LXD, find a snap's AppArmor or seccomp denials.
license: "Apache-2.0"
metadata:
  author: "Canonical"
  version: "1.8.0"
  summary: "Runs a snap in LXD: reports denials, devmode, store-review interfaces, and arch-aware test env; OCI reproducibility — never patches yaml."
  tags:
    - snap
    - snapcraft
    - lxd
    - security
    - validation
---

# Snap Validator

Provisions a clean LXD container, installs the locally built snap, exercises every declared
app and daemon, captures AppArmor/SecComp denials with `snappy-debug`, and **reports** the
plugs that are actually required. Classic-confinement snaps are excluded.

> **This skill never patches `snapcraft.yaml` and never rebuilds.** It validates and
> *reports*; the caller (typically `snap-builder`, acting through `snapcraft-author`)
> patches and rebuilds. This is true for every phase below, including the OCI reproducibility
> phase, which only computes and reports the diff.

**Every run** (OCI or source-built) gets a **devmode-first crash check** before the strict
scan (§2.5) and a **store-review-only interface cross-check** during the strict scan
(§3.4) — neither has any real OCI dependency; a build/exec correctness bug or a
store-review-only interface need can arise for a source-built snap just as much as an
OCI-derived one. A snap with snap options also gets a **snap option check** (§3.6) after
the strict scan.

**OCI mode.** For OCI-derived snaps the base flow is additionally wrapped with extra
behaviors — **architecture-aware environment selection** during the strict scan (§2.0),
and a **rootfs reproducibility diff** once confinement is clean (§3.5). These remain gated
on OCI mode and all remain report-only. In the base (source-code) case neither runs and the
output is byte-for-byte the original single-pass strict flow with the new fields null.

---

## Step 1: Discovery & Pre-Flight

### 1.1 Parse snapcraft.yaml

Read `snap/snapcraft.yaml` and extract:

- `snap_name` — value of the top-level `name:` key
- `confinement` — value of the top-level `confinement:` key (default: `strict`)
- `apps` — for each entry under `apps:`, record `name`, `command`, and `daemon` (null if absent)

### 1.1a Detect OCI mode

Read `$ANALYSIS_FILE` (`/tmp/snap-analysis-$(basename "$PWD").json`) when the caller
provides it — `snap-builder` passes this path. **OCI mode is true iff the analysis
file's top-level `oci` key is present.** If the analysis file was not passed, fall back to
detecting a `rootfs/` directory in the project root as a secondary signal. Resolve an
**effective target architecture**: `oci.target_arch` in OCI mode, otherwise the analysis
file's top-level `target_arch` (schema 1.2, general path) if present — either feeds the
arch-selection phase (§2.0). When OCI mode is true, also read `oci.reproducibility_baseline`
— only the reproducibility phase (§3.5) needs it and stays OCI-only. §2.5 (devmode) and §3.4
(store-review) run regardless of OCI mode. When there is no effective target architecture
(host-arch build, either mode), skip §2.0's cross-arch handling and leave `target_arch`/
`test_environment_used` at their null defaults (§4.2); always skip §3.5 outside OCI mode.

In either mode, also read the snap options the analysis records: top-level
`config_options[]` (source builds) and `oci.config_options[]` (OCI builds). §3.6 uses them.
Also note whether the manifest declares a `configure` hook (a `snap/hooks/configure` file,
or `configure` under `hooks:` in `snapcraft.yaml`).

### 1.2 Classic confinement gate

**If `confinement: classic`:** Output the message below and **STOP immediately**.

> ⛔ This snap uses classic confinement. Classic snaps are excluded from this skill —
> they run without AppArmor mediation and interface-based patching does not apply.

### 1.3 Categorise apps

From the parsed output, split apps into two lists:

- **CLI apps** — entries where `daemon` is `null`
- **Daemons** — entries with any `daemon` value (`simple`, `forking`, `oneshot`, `notify`,
  `dbus`)

Run every app as `snap run <snap-name>.<app>`. That works for an app named like its snap
too, whose `/snap/bin` command is plain `<snap-name>` (there is no `<snap-name>.<snap-name>`
command).

---

## Step 2: Environment Setup

Provision a clean container and install prerequisites. Replace `<snap-file>` with the
actual `.snap` filename found in the working directory. If no `.snap` exists, ask the
user to build one first (`snapcraft`).

### 2.0 Architecture-aware environment selection

When the effective target architecture (§1.1a — `oci.target_arch` in OCI mode, or the
general-path top-level `target_arch`) is set and **does not match the host architecture**, a
plain native `lxc launch ubuntu:24.04` cannot run the snap. Select the test environment
using the decision tree in `references/build-environments.md` (native LXD when arch
matches; an LXD remote on matching hardware; full-system emulation with snapd; or a
QEMU/binfmt smoke test when only a shallow "does it start" check is possible). Record the
choice as `test_environment_used` (e.g. `"native-lxd"`, `"lxd-remote"`,
`"qemu-user-static"`, `"image-garden"`). When an effective target architecture is set (OCI
mode, or a general-path `target_arch`) and matches the host, use native LXD and set
`test_environment_used` to `"native-lxd"`. When there is **no** effective target
architecture at all — the common general-path case, no `oci` block and no `target_arch`
field — this phase has nothing to act on; leave `test_environment_used` `null`.

**Use the local LXD server.** Denials of a snap inside a container are logged only in the
**LXD host's** kernel log, never in the container's journal (§3.1), so the container must
run on the machine you can read that log on. If `lxc remote get-default` isn't `local`,
write `local:snap-test-env` wherever this skill says `snap-test-env`. Before launching,
check that the host's kernel log is readable (membership in `adm` or `systemd-journal`):

```bash
[ -n "$(journalctl -k -n 1 -q --no-pager 2>/dev/null)" ] || echo "kernel log unreadable"
```

If it isn't, add a `denial-log-unreadable` diagnostic and stop: a scan that can't see
denials would report a blocked snap as clean.

**Check the default profile** (`lxc profile show local:default`): it must give the container a
network device and must not mount host directories. Otherwise launch with
`--no-profiles -s <storage-pool> -n <bridge>` (for example `-s default -n lxdbr0`).

```bash
# Native LXD (arch matches host) — the default
lxc launch ubuntu:24.04 snap-test-env \
  -c security.nesting=true \
  -c security.privileged=false

# Wait for initialisation
lxc exec snap-test-env -- cloud-init status --wait

# Silence the container's own syslog: its rsyslogd denials (about 20 a minute) fill the
# kernel's rate limit and hide the snap's denials. Mask the socket too, or it restarts it.
lxc exec snap-test-env -- systemctl mask --now rsyslog.service syslog.socket

# Install snappy-debug (a snap, not a Debian package)
lxc exec snap-test-env -- snap install snappy-debug

# Transfer the snap (Step 2.5 installs it)
lxc file push <snap-file>.snap snap-test-env/root/<snap-file>.snap
```

---

## Step 2.5: Devmode-first crash check

> **Run this before the strict scan (Step 3), for every snap.** See
> `references/install-and-verify.md`.

A snap can fail to *run at all* (wrong ELF interpreter, bad library layout, a build-time
bug unrelated to confinement) before confinement is ever exercised — this is most common
for OCI-derived snaps (foreign glibc, vendored binaries) but source-built snaps can hit it
too. Burning an LXD strict cycle on a snap that does not start is wasteful, so validate
startup in `--devmode` first, for every run:

```bash
# Inside the selected test environment
snap remove --purge <snap-name> 2>/dev/null || true
snap install --dangerous --devmode /root/<snap-file>.snap
# For daemons (they start at install; wait ~15 s, then check they're still running):
snap services <snap-name>                 # each must be "active", not activating/failed
snap logs -n 50 <snap-name>.<app>         # look for crash loops and startup errors
curl -s -m 5 localhost:<port>/ >/dev/null && echo "responds"   # if it serves a port
# For CLI apps (always bounded, so a GUI app waiting for a display can't hang the run):
# <args>: a harmless upstream usage from notes[] (--help only if the app supports it)
out=$(timeout 20 snap run <snap-name>.<app> <args> 2>&1); rc=$?   # the app's own exit status
printf '%s\n' "$out" | head -20; echo "exit: $rc"   # 124 = timed out
```

> **Ubuntu Core graphical snaps** (analysis `snap.target_os: ubuntu-core` and an app with
> the `gpu` extension or `wayland` plug, see `snapcraft-author/references/ubuntu-core-graphics.md`):
> the app's `bin/wayland-launch` command chain waits for a Wayland socket that an LXD
> container doesn't have.
> - A `timeout` exit (124), with output showing it waiting for the socket or warning that
>   `wayland` is not connected, is **expected**. It is not a crash: count it as a devmode
>   pass and add a `devmode_notes[]` entry saying the app wasn't run under a compositor.
> - The `daemon` service stays disabled, because the install hook sets `daemon=false`
>   outside Ubuntu Core. Don't start it.
> - An ELF or library error before the wait is still a failure.

Confirm the entrypoint/daemon starts without crashing and the logs show no ELF-interpreter
or library errors.

> **ELF interpreter crash pattern:** if starting the app fails with "No such file or
> directory" (or "required file not found") although the binary exists, its ELF interpreter
> points to a path that isn't in the installed snap. That, or a wrong `LD_LIBRARY_PATH`, is
> a **build-correctness** bug, not a confinement issue. Record it in `devmode_notes[]`
> (quote the log/exit evidence). `references/debugging.md` lists the tools for crashes.

- **Pass:** set `devmode_pass: true`, `devmode_notes: []`, and continue to Step 3.
- **Fail:** set `devmode_pass: false`, populate `devmode_notes[]`, write results, and
  **STOP before the strict scan.** snap-builder routes this to `snapcraft-author`'s
  build-fix branch (not the denial-patch loop) — do not suggest plugs or layouts for a
  crash-on-start failure.

---

## Step 3: Execution & Monitoring Loop

### 3.0 Reinstall strict and connect the declared plugs

Step 2.5 left the snap installed in devmode, where nothing is enforced. Reinstall it
strict, then connect every plug the snap declares that isn't connected yet. Otherwise a
manual-connect plug the manifest already has shows up as a denial, the patch step has
nothing to add, and the loop never converges.

```bash
lxc exec snap-test-env -- snap remove --purge <snap-name>
lxc exec snap-test-env -- snap install --dangerous /root/<snap-file>.snap
lxc exec snap-test-env -- snap debug confinement     # must print "strict"
# Connect each unconnected plug (Slot column "-") to the system slot
lxc exec snap-test-env -- snap connections <snap-name> |
  awk 'NR > 1 && $3 == "-" { print $2 }' |
  while read -r plug; do
    lxc exec snap-test-env -- snap connect "$plug" </dev/null || echo "not connected: $plug"
  done   # </dev/null: otherwise lxc exec reads the rest of the plug list
```

A plug that can't connect (no matching slot in the container: a content plug without its
provider, a gadget slot, a Store-only interface) stays unconnected. List it in the summary
(§5.2) and don't count denials that only it would fix as patch candidates. If
`snap debug confinement` prints anything other than `strict`, the container can't enforce
confinement: add a `diagnostics[]` entry (`confinement-not-enforced`) and stop.

Process each app in turn. Maintain a running denial log throughout.

**Exercise each app the way upstream uses it.** Confinement only denies what the app
actually does, so a bare run can miss a whole code path. Take the usage the analysis
records in `notes[]` (README examples, subcommands such as `serve`), run each of those
forms, and make each daemon do real work: send a request to its port or socket (for
example `curl -s localhost:<port>/` in the container) rather than just letting it idle.
Report which forms you ran.

### 3.1 CLI apps

Denials are read from the **host's** kernel log: the container's journal never gets
them. Each line names the container (`lxd-snap-test-env_`) and the snap's profile
(`profile="snap.…"` for AppArmor, `…:snap.…` in seccomp's `subj=`); the filter keeps only
those, dropping the container's own system denials and `snap-update-ns` lines (look at
those only when a layout fails). Always use `--since "$T"`: the filter matches by container
name, and the host log still holds denials from earlier containers of the same name.
Note the host time before each app runs.

```bash
T=$(date '+%Y-%m-%d %H:%M:%S')    # host time

# Run the app (bounded; an Ubuntu Core graphical app waits for Wayland — see Step 2.5)
lxc exec snap-test-env -- timeout 20 snap run <snap-name>.<app-name>
sleep 2

# Raw denials: AppArmor (apparmor="DENIED") and seccomp (audit type=1326)
DENIALS=$(journalctl -k --since "$T" --no-pager -o short |
  grep -E 'apparmor="DENIED"|type=1326' | grep 'lxd-snap-test-env_' |
  grep -E 'profile="snap\.|:snap\.')
printf '%s\n' "$DENIALS"
# Suggested plugs: feed the same lines to snappy-debug in the container
printf '%s\n' "$DENIALS" | lxc exec snap-test-env -- timeout 30 snappy-debug
```

**The kernel rate-limits these messages** (about 10 per 5 s without auditd), and the
container's own services produce denials too, so a run can lose some. The kernel says so
later, in a `kauditd_printk_skb: N callbacks suppressed` line. A new container's own
services are noisiest just after boot, so wait about 30 s after setup before the first run,
and at least 10 s between runs. If that line appears after `$T`, or an app's run comes back empty while the app
reported a permission error, run it again and merge the results. Never treat a run with
suppressed messages as clean, with one exception: if every denial visible in that run is a
kind already recorded as `expected` for that app (a daemon's many workers repeating the
same harmless denial fill the limit by themselves), the lost lines are almost certainly
repeats. Count the run, and say so in that denial's `reason`. Otherwise rerun the app at
most twice; if every run still had suppressed messages, add a `denial-check-incomplete`
diagnostic naming the app, so `clean` is false.

### 3.2 Daemons

```bash
T=$(date '+%Y-%m-%d %H:%M:%S')    # host time
# restart, not start: the service started at install, before §3.0 connected its plugs
lxc exec snap-test-env -- snap restart <snap-name>.<app-name>
sleep 30   # let the service run
lxc exec snap-test-env -- journalctl -u snap.<snap-name>.<app-name> --since "-1min" --no-pager | tail -50
lxc exec snap-test-env -- curl -s -m 5 localhost:<port>/ >/dev/null   # make it do real work
# Then collect denials and suggestions exactly as in §3.1, using the same host $T
```

### 3.3 Record each denial

For every denial captured, record:

1. **App name** — which app entry triggered it
2. **snappy-debug suggestion** — e.g., `suggested plug: network-bind`
3. **Raw AppArmor line** — for traceability in the summary
4. **Disposition and reason.** Not every denial is a bug: many well-behaved snaps log
   denials for access they don't need, and adding a plug to silence one grants more than the
   app needs. Classify each one:

   | Disposition | When | `interface_suggestion` |
   |---|---|---|
   | `fix` | The app needs the access: something it should do failed (an error, a non-zero exit, a failed request, a service that stopped) and an interface allows it | That interface |
   | `expected` | The app still does its job: the behaviour checks for this app passed (exit status, requests answered, service active, workers running as intended). Say which check passed in `reason` | `null`, so no one adds a plug the app doesn't need. Quote snappy-debug's suggestion in `reason` if it made one |
   | `investigate` | The app misbehaves but nothing points to an interface | `null` |

   Judge by behaviour, not by whether a plug exists. A denial can be `expected` only when
   that app's checks passed. `references/denial-to-interface.md` lists denials known to be
   harmless; for one not on that list, say in `reason` why the app is unaffected.

Consult `references/denial-to-interface.md` when snappy-debug gives no explicit
suggestion — it maps common denial patterns to the correct snap interface. When an app
fails without any denial (missing files, silent `EACCES`, a hang, a crash at launch), use
`references/debugging.md` (`snap run --strace`, `--debug-log`, `snap changes`, …) and
record what it shows in the summary. An error that doesn't stop the app goes in the
summary, not in `diagnostics[]`; when it comes with a denial (for example
`initgroups(_daemon_, …) failed (1: Operation not permitted)` with a seccomp `setgroups`
denial: snapd allows only `setgroups(0, …)`, and daemons that drop to `_daemon_` keep
running), record that denial as `expected`.

### 3.4 Store-review-only interface detection

Runs for every snap, OCI or source-built — this is a pure lookup-table check against
whatever interfaces are already being suggested/declared, with no OCI dependency.

Cross-reference every interface that was **denial-suggested** (Step 3.3) or already
**declared** in `snapcraft.yaml` against the known store-review-only list — interfaces that
cannot be self-connected and require Snap Store manual review:

`snapd-control`, `system-files`, `docker-support`, `kubernetes-support`.

For each match, add an entry to `store_review_interfaces[]` (the interface name and which
app needs it). See `references/install-and-verify.md` → "Identify store-review-only
interfaces early". These are reported, not blocking — they inform the user of extra Store
review time.

### 3.6 Snap option check

Runs for every snap, OCI or source-built, after the strict scan and while its daemons are
running. (§3.5 is the OCI reproducibility phase, described after Step 4.) It proves that
`snap set` works: snapd rejects every `snap set` on a snap without a `configure` hook,
and a strict scan never runs `snap set`, so it cannot catch this.

**When to run:**
- The analysis records at least one snap option (§1.1a): run the check below.
- The manifest has a `configure` hook but the analysis records no option: don't run
  `snap set`. Write `config_check` with `checked: false` and the reason in `notes`, for
  example `"configure hook present but the analysis records no snap option"`. This does
  not affect `clean`.
- No options and no `configure` hook: skip the check and leave `config_check: null`.

**Choose the option and the value:**
1. If an `enum` option has another value in `allowed_values` besides its current one, use
   it: set that other value, then restore the original. Record `value_changed: true`.
2. Otherwise re-apply one option's current value, whatever its type (port, integer,
   boolean, path or string). Prefer an option with `restart_required: true`, so the
   hook's restart path runs. Record `value_changed: false`. Never set any of these types
   to a different value: the validator cannot know which other values are safe.

Read the current value with `snap get`. A non-zero exit or empty output means the key is
unset. Re-applying an unset key means `snap unset`, which also runs the `configure` hook.

```bash
SNAP=<snap-name>; KEY=<key>
CUR=$(lxc exec snap-test-env -- snap get "$SNAP" "$KEY" 2>/dev/null) || CUR=""

# Enum option with another allowed value <other>: change, check daemons, restore
lxc exec snap-test-env -- snap set "$SNAP" "$KEY=<other>"
#   ... check daemons (below) ...
lxc exec snap-test-env -- snap set "$SNAP" "$KEY=$CUR"   # or: snap unset "$SNAP" "$KEY" if CUR was empty

# Any other option: re-apply the current value
if [ -n "$CUR" ]; then
    lxc exec snap-test-env -- snap set "$SNAP" "$KEY=$CUR"
else
    lxc exec snap-test-env -- snap unset "$SNAP" "$KEY"
fi
```

**Check the result:**
- **Exit status.** Every `snap set`/`snap unset` must exit `0`. On failure, set
  `set_ok: false`, leave `daemons_active: null`, and add a diagnostic:
  `{"code": "config-set-failed", "message": "<the command and snapd's full error>"}`.
  Stop the check there and don't try the restore step.
- **Daemons.** After each successful `snap set` (wait about 5 s for a restart to finish),
  every daemon in `snap services <snap-name>` must still be `active`. Record
  `daemons_active: true` or `false`; on `false`, note which daemon stopped in `notes` and
  add its `journalctl -u snap.<snap-name>.<app-name>` tail.
- **Denials.** Re-collect AppArmor/SecComp lines as in §3.2. Add any new denial to
  `denials[]` (Step 3.3), with the app that triggered it.

Record `key` and `value` (the value that was set; for an enum, the other value; `null`
when the key was unset and `snap unset` ran).

---

## Step 4: Write Results

### 4.1 Map each denial to its app

Identify which `apps:` entry in `snapcraft.yaml` caused each denial.

### 4.2 Write snap-validation-results.json

Write `snap-validation-results.json` to the project root using this schema. Always write
the current version, `"1.3"`. All base fields are unchanged; the OCI fields and
`config_check` are optional and take their null/empty defaults in the base case, so older
consumers keep working:

```json
{
  "schema_version": "1.3",
  "snap_name": "<name>",
  "confinement": "<confinement>",
  "clean": false,
  "denials": [
    {
      "app": "<app-name>",
      "interface_suggestion": "<plug-name, or null when no interface is needed or exists>",
      "disposition": "fix | expected | investigate",
      "reason": "<for expected/investigate: the behaviour evidence or what to look at>",
      "raw_denial": "<full AppArmor/SecComp log line>"
    }
  ],
  "diagnostics": [],

  "oci_mode": false,
  "devmode_pass": null,
  "devmode_notes": [],
  "target_arch": null,
  "test_environment_used": null,
  "store_review_interfaces": [],
  "reproducibility": null,

  "config_check": {
    "checked": true,
    "key": "<key>",
    "value": "<value set, or null after snap unset>",
    "value_changed": false,
    "set_ok": true,
    "daemons_active": true,
    "notes": []
  }
}
```

- Set `"clean": true` only when `devmode_pass` is true, `diagnostics[]` is empty and every
  denial is `expected`. A clean run can still list expected denials; the summary shows them
  with their reasons so a person can check them.
- Set `"interface_suggestion"` to the plug name from snappy-debug, or look up the denial
  in `references/denial-to-interface.md` if snappy-debug gives no suggestion.
- Write one denial object per unique `(app, interface_suggestion)` pair, or per unique
  `(app, operation or syscall)` when the suggestion is `null` — deduplicate.
- Use `diagnostics[]` for every failure that is not a confinement denial, such as a
  missing `.snap` artifact (`missing-snap`) or a rejected `snap set` (`config-set-failed`,
  §3.6). Each entry has a machine-readable `code` and a human-readable
  `message`; keep `denials[]` exclusively for valid denial objects.
- **`devmode_pass`/`devmode_notes[]`** are populated from Step 2.5 for every run, OCI or
  source-built — `devmode_pass` is `true`/`false`.
- **`store_review_interfaces[]`** is populated from Step 3.4 for every run, OCI or
  source-built — it stays `[]` only when the snap genuinely needs none of the four
  store-review-only interfaces.
- **`target_arch`/`test_environment_used`** come from Step 2.0's effective target
  architecture (§1.1a) — `oci.target_arch` in OCI mode, or the general-path `target_arch` —
  and stay `null` when there is no effective target architecture at all.
- **`config_check`** comes from Step 3.6 for every run, OCI or source-built. It is `null`
  only when the snap has no snap options and no `configure` hook.
- **OCI-only fields:** set `oci_mode: true` in OCI mode. `reproducibility` is populated
  only by Step 3.5 (below), otherwise `null`.
- When `devmode_pass: false`, write the results and stop after Step 2.5: `clean: false`,
  `denials: []`, and **no diagnostic** for the crash (it's in `devmode_notes[]`). snap-builder
  sends a diagnostic to "stop and report", but a devmode failure to snapcraft-author's
  build-fix branch, so a diagnostic here would skip the fix. `config_check` is `null`.

**Do not patch `snapcraft.yaml` or rebuild the snap.** The caller (or the
`snap-builder` skill) is responsible for acting on the results.

---

## Step 3.5: Rootfs reproducibility check (OCI mode only)

> **OCI mode only, and only when invoked for the reproducibility check** — snap-builder
> calls this once the denial loop is clean (Phase 3.5). Skip in the base case. **Report only — this
> skill never patches or rebuilds.**

Prove the recipe reproduces the snap from a clean extraction:

1. Re-extract the original image using `oci.reproducibility_baseline.tarball_path` and
   `extraction_command_recorded`, adding `--output-folder` set to a **new absolute path
   outside the project** (`R=$(mktemp -d)/extract`). Never replay it without that flag:
   docker-to-snap's default output folder is the project itself, and it deletes `rootfs/`,
   `snap/` and `build_scripts/` there before extracting. Only `$R/rootfs/` matters.
2. Compare it with the working tree, contents and metadata. `--no-dereference` matters:
   the image's absolute symlinks dangle on both sides, and plain `diff -r` reports them
   as errors.
   ```bash
   diff -rq --no-dereference "$R/rootfs/" rootfs/
   # permission, owner and symlink-target differences (diff -r doesn't see them)
   diff <(cd "$R/rootfs" && find . -printf '%p %m %u %g %l\n' | sort) \
        <(cd rootfs && find . -printf '%p %m %u %g %l\n' | sort)
   ```
   Delete `$R` afterwards.
3. Populate the `reproducibility` block and **report** — do not encode overrides or swap
   directories here:

```json
"reproducibility": {
  "checked": true,
  "diffs": [ { "path": "...", "kind": "added | removed | modified", "detail": "..." } ],
  "clean": true
}
```

- `kind`: `added` = present only in working `rootfs/`; `removed` = present only in
  `rootfs_original/`; `modified` = content/symlink/permission/owner differs.
- Set `"clean": true` and `"diffs": []` when the diff is empty (the recipe is fully
  reproducible).
- If the original image cannot be reproduced (no tarball, download fails), set
  `"checked": false`, leave `diffs: []`, and note the reason in `devmode_notes`/summary.

snap-builder routes any non-empty `diffs[]` to `snapcraft-author` (which encodes them as
override steps) and loops back; this skill's role ends at reporting the diff.

---

## Step 5: Completion & Cleanup

### 5.1 Confirm clean run

A clean run is when all apps and daemons finish without producing any AppArmor/SecComp
denials, and no diagnostic was recorded (including a failed snap option check).
`snap-validation-results.json` will have `"clean": true`.

### 5.2 Present summary table

| App / Daemon | Denial | Disposition | Plug suggested / reason |
|---|---|---|---|
| `<app-name>` | `<denial or "None">` | `fix` / `expected` / `investigate` | `<plug, or the reason>` |

Always report devmode pass/fail (with any ELF-crash note), store-review-only interfaces
required, and any declared plug §3.0 couldn't connect. When `config_check` is non-null, report the snap option check: the key, the
value set, whether it was changed (enum) or re-applied, and whether `snap set` succeeded
and daemons stayed active, or why the check did not run. In OCI mode, also report: the test environment used and reproducibility status
(clean / N diffs).

### 5.3 Cleanup — always execute

```bash
lxc delete --force snap-test-env    # local:snap-test-env when the default remote isn't local
```

> ⚠️ Run this even if earlier steps failed.

---

## Error Handling

| Situation | Action |
|---|---|
| No `.snap` file found | Write `snap-validation-results.json` with `"clean": false`, `denials: []`, and a `missing-snap` diagnostic; stop |
| LXD not installed or unavailable | Stop: "lxc is not available on this system" |
| `snap install` fails | Report exact error; do not continue |
| Denial with no snappy-debug suggestion | Read `references/denial-to-interface.md` |
| Container creation fails | Try `ubuntu:noble` as an alternative image |
| `cloud-init` times out | Wait 60 s and retry; if still failing, recreate container |
| Devmode start fails | Set `devmode_pass: false` + `devmode_notes[]`; stop before strict scan; caller runs the build-fix branch |
| Target arch ≠ host (OCI or general path) | Select an environment per `references/build-environments.md`; record `test_environment_used` |
| `snap set`/`snap unset` fails in §3.6 | Add a `config-set-failed` diagnostic with snapd's error; set `config_check.set_ok: false` and `clean: false`; skip the restore step |
| Configure hook present, no snap option recorded | Set `config_check.checked: false` with the reason in `notes`; do not fail the run |
| Original image not reproducible (OCI) | Set `reproducibility.checked: false`; note the reason; do not fail the run |

---

## Resources

| File | Purpose |
|---|---|
| `references/denial-to-interface.md` | Maps AppArmor denial patterns to snap interface names |
| `references/install-and-verify.md` | Devmode install, ELF-crash pattern, `snap try`, store-review-only interface identification |
| `references/build-environments.md` | Architecture-aware test-environment decision tree (OCI cross-arch) |
| `references/debugging.md` | Which debugging tool to use for each symptom: strace, launch logs, hooks, libraries, a debugger |
