---
name: snap-builder
description: >
  Start here to package any application as a snap, from source code or a
  Docker/OCI image. Runs the full pipeline (analyze, write snapcraft.yaml, build, test in
  LXD, patch, rebuild) by delegating to the other snap skills, and loops until the snap
  runs clean. WHEN: package this as a snap, make a snap, convert to snap, docker image to
  snap, build and test a snap.
license: "Apache-2.0"
metadata:
  author: "Canonical"
  version: "2.5.0"
  summary: "End-to-end snap pipeline for source or OCI input: delegates analysis, packaging, validation, and iterative patching to focused sub-agents."
  tags:
    - snap
    - snapcraft
    - orchestration
    - canonical
    - linux
    - pipeline
---

# Snap Builder

Runs the full snap packaging pipeline by delegating each phase to a focused sub-agent.
Each sub-agent works with minimal context, communicates through files on disk, and exits
when its phase is done. This skill manages control flow and the patch loop.

## How to delegate

Every step below that hands work to a skill ("Delegate to: `<skill>`", and the build-fix
hand-off in step 3.3) works the same way:

1. **Spawn a fresh subagent for that step.** Don't reuse one across phases: each stage
   should start clean and know only what its brief says.
2. **Brief it with this template.** The first line names the skill, so the subagent
   doesn't have to guess:

   > Load the `<skill>` skill and follow it for this task. Do only what that skill
   > describes, and write only the files it owns.
   > Context: `<the bullets listed under that step>`
   > When done, reply with one short paragraph: what you wrote (paths), whether it
   > succeeded, and anything the skill says to report. Don't paste file contents.

3. **Check the result on disk,** not just the reply: the step's "Wait until …" file must
   exist (and, for JSON, parse) before you continue.

**If you can't spawn subagents or load skills by name** (some agents can't), run the
step yourself: read that skill's `SKILL.md` from its install directory, follow it for
this step only, and keep to the same files and outputs.

---

## File Contracts

The sub-agents communicate exclusively through these files. `snap-analysis.json` is a
transient hand-off artifact and lives under `/tmp` (project-scoped:
`/tmp/snap-analysis-$(basename "$PWD").json`); the rest live in the project root.
`snap-analysis.json` is at schema **`1.6`**; `snap-validation-results.json` is at schema
**`1.3`** — both additive over their prior versions (new optional fields only), so an older
producer/consumer still interoperates. Producers always write the current version.

| File | Written by | Read by | Purpose |
|---|---|---|---|
| `/tmp/snap-analysis-<dir>.json` | snap-analyzer **or** snap-oci-analyzer | snapcraft-author, snap-validator | Full packaging specification (transient); an `oci` key marks container input, a top-level `target_arch` marks a non-host source build; snap options are in `config_options[]` (source) or `oci.config_options[]` (OCI) |
| `snap/snapcraft.yaml` | snapcraft-author | snap-validator, snapcraft-author (patch) | Snap manifest (snapcraft-author is the sole writer) |
| `snap-validation-results.json` | snap-validator | snapcraft-author (patch), snap-builder | Denial report + diagnostics + devmode / store-review findings and snap option check (`config_check`) (every run) + (OCI) reproducibility findings |

> **Input type.** Exactly one analyzer runs per pipeline: `snap-analyzer` for source-code
> projects, `snap-oci-analyzer` for OCI/container input (Docker Hub URL, image reference,
> `docker save` tarball, or pre-extracted `config.json`+`rootfs/`). Both emit the same
> `snap-analysis.json` contract; container input adds an `oci` block (with its own
> `oci.target_arch`), source input may add a top-level `target_arch` (Phase 0.1a). Phase 0
> selects; every later phase is producer-agnostic.

---

## Phase 0: Pre-flight

Before delegating anything, verify prerequisites directly:

```bash
lxc --version       # LXD required for validation
snapcraft --version # snapcraft required for packaging
ls                  # confirm project root is not empty
```

| Check | Failure action |
|---|---|
| `lxc` not found | Stop: "LXD is required. Install with: `snap install lxd && lxd init --auto`" |
| `snapcraft` not found | Stop: "snapcraft is required. Install with: `snap install snapcraft`" |
| Working directory empty, and the request names no image | Stop: "No source files found. Run from the project root." (An image reference needs no project files.) |

### 0.1 Detect input type

Decide which analyzer Phase 1 delegates to:

```bash
ls config.json rootfs/ 2>/dev/null   # pre-extracted OCI artifacts
ls *.tar 2>/dev/null                  # docker save tarball
```

- **`config.json` + `rootfs/` present**, **a `*.tar` present**, or **the user's request
  names a Docker Hub URL / image reference** (e.g. `nginx:1.27`, `quay.io/org/app:tag`,
  `https://hub.docker.com/_/nginx`) → **OCI path** (`snap-oci-analyzer`).
- **Otherwise** (a source-code project) → **source path** (`snap-analyzer`).
- **Ambiguous** (both source files and an image reference, or neither) → ask the user which
  they want to package.

### 0.1a Target-architecture pre-flight (source path only)

Source-path snaps have no built-in architecture signal (unlike OCI images, whose metadata
gives `snap-oci-analyzer` an authoritative arch). Ask once, up front: **build for the host
architecture unless told otherwise.** Default to the host arch (`dpkg --print-architecture`)
without asking if the user's request doesn't mention cross-compilation, an IoT/embedded
target, or a specific non-host architecture; ask explicitly only when the request is
ambiguous about target hardware. Record the answer — `null` for "host architecture" or one
of `amd64`/`arm64`/`armhf`/`i386`/`ppc64el`/`s390x`/`riscv64` — and pass it to
`snap-analyzer` in Phase 1 so it lands in `snap-analysis.json`'s top-level `target_arch`
field. **No-op on the OCI path** — `snap-oci-analyzer`'s `oci.target_arch` inference already
covers it; skip this step entirely when Phase 0.1 selected the OCI path.

### 0.1b Base and target OS named in the request (both paths)

Don't ask here; the analyzer recommends both, and Phase 1.5 confirms them. Only note what
the user's request already says:
- **A base** ("as a core24 snap", "on core26") → `USER_BASE`. Source path only: the OCI path
  keeps the docker-to-snap scaffold's base.
- **A target OS** ("for Ubuntu Core", "on an IoT device", "kiosk on Ubuntu Frame") →
  `USER_TARGET_OS=ubuntu-core`. Desktop or server wording ("on my laptop", "for Ubuntu
  Server") → `USER_TARGET_OS=ubuntu`.

Pass whatever is set to the analyzer in Phase 1, and don't ask about it again in Phase 1.5.

### 0.2 OCI dependency check (OCI path only)

Only when the OCI path is selected, verify the container tooling up front (the analyzer
re-checks and can install, but failing fast here is cheaper):

```bash
for t in skopeo umoci jq; do command -v "$t" >/dev/null || echo "missing: $t"; done
```

If any are missing, note that `snap-oci-analyzer`'s Phase 0a
(`ensure_dependencies.py --install -y`) will attempt to install them; stop only if that
later fails.

The OCI path also needs the `docker-to-snap` tool, which comes from
<https://github.com/canonical/docker-to-snap>. Use it if `docker-to-snap` is already on the `PATH`,
then a copy at `./docker-to-snap`; only if neither exists, clone the repo (or update an
existing clone):

```bash
if command -v docker-to-snap >/dev/null; then
  DOCKER_TO_SNAP=$(command -v docker-to-snap)
elif [ -x ./docker-to-snap ]; then
  DOCKER_TO_SNAP=./docker-to-snap
else
  command -v git >/dev/null || { echo "missing: git" >&2; exit 1; }
  D2S_DIR=/tmp/docker-to-snap
  if [ -d "$D2S_DIR/.git" ]; then
    git -C "$D2S_DIR" pull --ff-only
  else
    # The repository may be private: HTTPS without credentials fails, so fall back to SSH.
    git clone https://github.com/canonical/docker-to-snap "$D2S_DIR" 2>/dev/null ||
      git clone git@github.com:canonical/docker-to-snap.git "$D2S_DIR"
  fi
  DOCKER_TO_SNAP="$D2S_DIR/docker-to-snap"
fi
test -x "$DOCKER_TO_SNAP" || echo "docker-to-snap not found/executable at $DOCKER_TO_SNAP"
```

| Check | Failure action |
|---|---|
| `git` not found (and `docker-to-snap` is on neither the `PATH` nor `./`) | Stop: "git is required to fetch docker-to-snap. Install with: `sudo apt install git`" |
| Clone fails over HTTPS and SSH, or `docker-to-snap` is not executable afterwards | Stop and report the exact git error; point the user to <https://github.com/canonical/docker-to-snap> (it may need GitHub access) |

Pass the resolved `$DOCKER_TO_SNAP` path to `snap-oci-analyzer` in Phase 1. Skip this
check entirely on the source path.

### 0.3 Resolve the analysis path

Resolve the analysis path once and reuse it for every phase:

```bash
ANALYSIS_FILE="/tmp/snap-analysis-$(basename "$PWD").json"
```

If `$ANALYSIS_FILE` already exists (or a legacy `./snap-analysis.json`), ask the user
whether to reuse it or regenerate. If `snap-validation-results.json` already exists,
delete it before starting:

```bash
rm -f snap-validation-results.json
```

---

## Phase 1: Analysis

**Delegate to: `snap-analyzer` (source path) or `snap-oci-analyzer` (OCI path)** — chosen
by Phase 0.1.

Brief the subagent (see **How to delegate**) with this context:
- Run from the current working directory (project root)
- Goal: write the analysis to `$ANALYSIS_FILE` (`/tmp/snap-analysis-$(basename "$PWD").json`)
- **OCI path:** also pass the input (Docker Hub URL / image reference / tarball path, or
  the pre-extracted `config.json`+`rootfs/`) so the analyzer can download/extract, plus
  the Phase 0.2 `$DOCKER_TO_SNAP` path (tool source:
  <https://github.com/canonical/docker-to-snap>).
- **Source path:** also pass the Phase 0.1a target-arch answer so it lands in the analysis's
  top-level `target_arch` field.
- **Both paths:** pass `USER_BASE` (source path only) and `USER_TARGET_OS` from Phase 0.1b
  or Phase 1.5, when set, as the user's choices.

Wait until `$ANALYSIS_FILE` is present and contains valid JSON before continuing.

**OCI path: the project root moves.** docker-to-snap writes its project (scaffold
`snap/snapcraft.yaml`, `rootfs/`, `build_scripts/`) to `oci.docker_to_snap_output_dir`.
From Phase 2 on, use that directory as the project root: snapcraft-author builds there and
the `.snap` and `snap-validation-results.json` land there. The
`snap-oci-analyzer` output additionally carries an `oci` block (schema `1.1`); the
`snap-analyzer` output may instead carry a top-level `target_arch` (schema `1.2`) when a
non-host architecture was requested — every later phase treats both uniformly.

If `$ANALYSIS_FILE` reports `"confinement": "classic"`, the user has already been
prompted and confirmed classic confinement during the analysis phase. Skip the validation
and patch loop (Phase 3) — validation does not apply to classic snaps — and proceed directly
to the **Final Report (Phase 4)**, noting the skip and reminding the user of the Store
approval requirement and Ubuntu Core incompatibility. (OCI analyses should be `strict`;
classic is a source-path edge case.)

---

## Phase 1.5: Confirm the Base and Target OS

Read `snap.base`, `snap.base_reason`, `snap.target_os` and `snap.target_os_reason` from
`$ANALYSIS_FILE` (an analysis without `target_os` means `ubuntu`). Ask the user **once**,
showing the recommendation and its reasons. Leave out what the request already named
(Phase 0.1b), and skip the question entirely if both were named.

> I'll build this on **core26** (no Ubuntu release found in the project, so the default)
> for **regular Ubuntu** (desktop/server) (no Ubuntu Core signs in the repository).
> - Keep both
> - Change the base (core22 / core24 / core26)
> - It's for Ubuntu Core / IoT devices
>
> On Ubuntu Core, snaps can't use desktop extensions or classic confinement, and graphical
> apps run under Ubuntu Frame. Pick Ubuntu Core if the snap will run on Core devices at
> all, even if it also runs on desktops.

On the **OCI path**, ask about the target OS only, because the scaffold's base is kept.

- **Kept both** → continue to Phase 2 with the analysis unchanged.
- **Changed anything** → set `USER_BASE` / `USER_TARGET_OS` and **re-run Phase 1 with the
  same analyzer** (regenerate, don't reuse). Never edit `$ANALYSIS_FILE` yourself: the
  analyzer owns these decisions and the rules that follow from them (extensions, graphics,
  confinement). Don't ask again after the re-run.
- Choosing Ubuntu Core for an analysis that recorded `confinement: classic` means the
  analyzer re-runs with strict confinement. Say so when the user chooses it.

---

## Phase 2: Initial Packaging

**Delegate to: `snapcraft-author`**

Brief the subagent (see **How to delegate**) with this context:
- The analysis is at `$ANALYSIS_FILE` (`/tmp/snap-analysis-$(basename "$PWD").json`)
- No `snap-validation-results.json` is present (initial packaging mode — Step 2a)
- Goal: write `snap/snapcraft.yaml`, `snap/hooks/*`, `SNAP_PACKAGING.md`, and produce a
  built `.snap` file in the project root

No pipeline-level branch is needed here: `snapcraft-author` self-detects the `oci` key and
takes its OCI rendering path (Step 2a variant) or the source path automatically.

Wait until a `.snap` file exists in the project root before continuing.

---

## Phase 3: Validation & Patch Loop

Three independently-capped counters run in this phase; track each separately:

| Counter | Cap | Trigger |
|---|---|---|
| Denial-patch iterations | **5** | `clean: false` with denials |
| Devmode build-fix iterations | **3** | `devmode_pass: false` |
| Reproducibility iterations (OCI, Phase 3.5) | **3** | non-empty `reproducibility.diffs[]` |

### 3.1 Delete previous results

```bash
rm -f snap-validation-results.json
```

### 3.2 Delegate to: `snap-validator`

Brief the subagent (see **How to delegate**) with this context:
- The `.snap` file in the project root is the target
- `snap/snapcraft.yaml` is available for reference
- **`$ANALYSIS_FILE` is available** (`/tmp/snap-analysis-$(basename "$PWD").json`) — pass it
  so the validator can detect OCI mode (its `oci` key), read `oci.target_arch` /
  `oci.reproducibility_baseline`, and read the snap options to check
- Goal: run all apps and daemons in a clean LXD container, capture any AppArmor/SecComp
  denials, check that `snap set` works when the snap has snap options, and write
  `snap-validation-results.json`

Wait until `snap-validation-results.json` is present before continuing.

### 3.3 Check results

Read `snap-validation-results.json`, and branch on the *kind* of result:

1. **`diagnostics[]` is non-empty** → stop and report the diagnostics. (A devmode crash
   carries no diagnostic; it is case 2.) These are non-denial
   failures, not denial-patch candidates: found before the snap runs (for example, a missing
   `.snap`) or while exercising it. A `config-set-failed` diagnostic means snapd rejected
   `snap set`, usually because the snap has no `configure` hook; show snapd's error and
   don't send it to patch mode. The fix is to re-run analysis and packaging so the hook is
   generated.
2. **`devmode_pass == false`** → this is a **build-correctness** failure, not a
   denial — can arise for any snap, OCI or source-built. If the devmode build-fix counter
   < 3, delegate to `snapcraft-author`'s **build-fix branch** (Step 2b case (c) — consumes
   `devmode_notes[]`, does **not** touch plugs/layouts), rebuild, increment the devmode
   counter, and return to **Step 3.1**. If the counter = 3, exit the loop to Phase 4 and
   report the devmode failure separately (do **not** count these against the 5-iteration
   denial cap).
3. **`clean == true`** → the denial loop is done (any denials left are `expected`). If OCI
   mode, go to **Phase 3.5** (reproducibility); otherwise go to **Phase 4**.
4. **`clean == false`** with at least one `fix` denial (or one without a `disposition`) →
   if the denial counter < 5, continue to Step 3.4; if = 5, exit the loop to Phase 4
   carrying the unresolved denials for the final report.
5. **`clean == false`** with only `expected` and `investigate` denials → exit the loop to
   Phase 4: patching can't help. Report the `investigate` ones under "Unresolved Denials".

### 3.4 Delegate to: `snapcraft-author` (patch mode)

Brief the subagent (see **How to delegate**) with this context:
- `snap-validation-results.json` is present with `"clean": false`
- Goal: patch `snap/snapcraft.yaml` with the suggested interfaces/layouts (Step 2b), then
  rebuild the snap (Step 3), producing a new `.snap` file

Wait until a new `.snap` file is present before continuing.

Increment the denial-patch iteration count and return to **Step 3.1**.

---

## Phase 3.5: Reproducibility Loop (OCI mode only)

Runs once the denial loop exits clean (Phase 3.3 case 3) in OCI mode. Cap: **3**
iterations, tracked separately from the other two counters.

### 3.5.1 Delegate to: `snap-validator` (reproducibility check)

Brief a fresh subagent (see **How to delegate**) with the same context as Phase 3.2, and
tell it to run the **rootfs reproducibility check** (its Step 3.5): re-extract from `oci.reproducibility_baseline`, `diff -rq`, and
populate the `reproducibility` block in `snap-validation-results.json`. It reports only.

### 3.5.2 Check the diff

- If `reproducibility.clean == true` (or `checked == false` because the image cannot be
  re-extracted) → **exit to Phase 4**; note the outcome for the report.
- If `reproducibility.diffs[]` is non-empty and the counter < 3 → continue to Step 3.5.3.
- If non-empty and the counter = 3 → exit to Phase 4, carrying the unresolved diffs for the
  "Unresolved Reproducibility Diffs" section.

### 3.5.3 Delegate to: `snapcraft-author` (patch mode) + re-enter Phase 3

Delegate to `snapcraft-author`'s Step 2b case (d): encode each diff as an
`override-build`/`override-prime` step and rebuild. Because a new override can in principle
reintroduce a confinement denial, **return to the full Phase 3 denial scan** (Step 3.1) with
the rebuilt `.snap`, then come back to Phase 3.5. Increment the reproducibility counter.

---

## Phase 4: Final Report

Present a consolidated summary to the user.

### Pipeline Summary

| Item | Value |
|---|---|
| Snap name | `<project.name>` from `snap-analysis.json` |
| Analyzer used | `snap-analyzer` (source) or `snap-oci-analyzer` (OCI) |
| Base | `<snap.base>` (`<snap.base_reason>`) |
| Target OS | `ubuntu` / `ubuntu-core` (`<snap.target_os_reason>`) |
| Confinement | `<snap.confinement>` |
| Plugin | `<build.plugin>` (`<build.plugin_reason>`) |
| Target architecture | `<oci.target_arch>` (OCI), `<target_arch>` (source, if non-host), or `—` (host arch) |
| Denial-patch iterations | `<N>` |
| Devmode | ✅ pass / ⚠️ failed after 3 build-fix attempts |
| Store-review-only interfaces | list from `store_review_interfaces[]`, or `None` |
| Reproducibility | ✅ clean / ⚠️ N unresolved diffs after 3 iterations / `—` (non-OCI) |
| Snap option check | ✅ `<key>` changed to `<value>` / ✅ `<key>` re-applied / ⚠️ not run: `<reason>` / ❌ failed / `—` (no snap options) |
| Final status | ✅ Clean (N expected denials listed below) / ⚠️ Unresolved denials after 5 iterations / ⚠️ Denials to investigate |

### Files Produced

| File | Purpose |
|---|---|
| `snap/snapcraft.yaml` | Snap manifest |
| `snap/hooks/*` | Lifecycle hooks (if any were generated) |
| `SNAP_PACKAGING.md` | Build, install, and connection guide |
| `<name>_<version>_<arch>.snap` | Built snap package |
| `/tmp/snap-analysis-<dir>.json` | Analysis artifact (transient, in `/tmp` — no cleanup needed) |
| `snap-validation-results.json` | Results of the last validation run |

### Interfaces Requiring Manual Connection

List every interface from `$ANALYSIS_FILE` where `"auto_connected": false`, with the
exact `snap connect <snap-name>:<plug> :<interface>` command for each.

### Snap Options (if any)

List every snap option from `config_options[]` (source) or `oci.config_options[]` (OCI),
with its default and a `snap set` example, for example
`sudo snap set <snap-name> <key>=<value>`. Then state the result of the validator's option
check from `config_check`:

- `checked: true`, `set_ok: true` and `daemons_active: true` → the check passed. Say
  whether it changed a value (`value_changed: true`, an enum) or re-applied the current
  one. Only in this case describe the snap as configurable with `snap set`.
- `checked: false` → the keys were not tested; give the reason from `notes`.
- `set_ok: false` or `daemons_active: false` → the check failed; show the diagnostic or
  notes.

### Ubuntu Core Target (if `snap.target_os` is `ubuntu-core`)

Say plainly that validation ran in an LXD container, **not on an Ubuntu Core device**, so
denials that only appear on Core (for example no compositor, or GPU content not connected)
were not caught. For a graphical snap, point to `SNAP_PACKAGING.md` for the Ubuntu Frame
and `setup.sh` steps.

### Store-Review-Only Interfaces (if any)

If `store_review_interfaces[]` is non-empty, list each interface and the app that needs it,
and warn that these (`snapd-control`, `system-files`, `docker-support`,
`kubernetes-support`) cannot be self-connected — the snap needs Snap Store manual review
before distribution. See `snap-validator`'s `references/install-and-verify.md`.

### Expected Denials (if any)

List each `expected` denial with its app and `reason`, and say that these are logged but
don't affect the app, so no plug was added for them. Someone should glance at the reasons.

### Unresolved Denials (if loop exhausted, or any `investigate` denial)

If the loop hit the 5-iteration limit, or a denial is marked `investigate`, list those
entries from the final `snap-validation-results.json` and suggest:

1. Run `snap run --shell <snap-name>.<app>` and reproduce the failure manually
2. For failures without a clear denial, use `snap-validator`'s `references/debugging.md`
   (`snap run --strace`, `--debug-log`, `snap changes`, …)
3. Consult `snap-validator`'s `references/denial-to-interface.md`

### Unresolved Reproducibility Diffs (OCI mode, if loop exhausted)

If the Phase 3.5 reproducibility loop hit its 3-iteration cap, list the remaining
`reproducibility.diffs[]` entries (path + kind) and suggest:

1. Inspect the delta manually against `rootfs_original/` and encode it as an
   `override-build`/`override-prime` step in `snap/snapcraft.yaml`
2. Consult `snapcraft-author`'s `references/override-steps-guide.md` for the command idiom
3. Rebuild and re-run the validator's reproducibility check

### Next Steps

End by offering, in one line each: to publish with `snap-publisher`, and to add a CI
workflow that builds the snap on every push (snap-publisher's `references/ci-cd.md`).

---

## Error Handling

| Situation | Action |
|---|---|
| snap-analyzer / snap-oci-analyzer fails or produces invalid JSON | Stop; show the error; ask user to check the project or image reference |
| OCI dependencies unresolvable (`skopeo`/`umoci`/`jq`) | Stop; show `ensure_dependencies.py` stderr; the OCI path cannot proceed without them |
| snapcraft-author build fails after 3 rebuild attempts | Stop; show the last `snapcraft pack` error output |
| Devmode build-fix loop exhausted (3 attempts) | Exit to Phase 4; report the devmode failure and `devmode_notes[]` separately from denials |
| Reproducibility loop exhausted (3 iterations, OCI) | Exit to Phase 4; list unresolved diffs in the "Unresolved Reproducibility Diffs" section |
| snap-validator fails to write results | Stop; show the error; suggest running it standalone |
| Validator reports diagnostics | Stop; show each diagnostic; fix the reported failure before rerunning validation (for `config-set-failed`, make sure the analysis lists `configure` and re-run packaging) |
| LXD container creation fails | Let snap-validator handle the retry logic |
| Classic confinement confirmed after Phase 1 | Skip Phase 3; proceed to the Final Report (Phase 4); remind user of Store approval requirement and Ubuntu Core incompatibility |
| `.snap` file missing after snapcraft-author runs | Stop; show the last build output |
