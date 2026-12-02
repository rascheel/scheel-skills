## Why

Every source-built snap gets `base: core24`. snap-analyzer writes it, snapcraft-author
renders it as "always core24", and the snapcraft-author spec requires it. Nothing looks at
which Ubuntu release the project targets, and nobody asks the user. core26 is the current
base, and the OCI path already follows the docker-to-snap scaffold's core26.

The pipeline also has no idea what the snap will run on. Whether the target is an Ubuntu
Core / IoT device or regular Ubuntu (desktop or server) decides two packaging rules that
the skills don't follow today:

- **Extensions.** On Ubuntu Core / IoT targets, snaps must not use desktop extensions
  (`gnome`, `kde-neon` and so on). The one exception is `gpu`, which the official IoT
  examples use to provide the GPU libraries. Elsewhere an extension is the preferred way to pull in a desktop
  stack. Today the reference recommends extensions unconditionally, and the choice is made
  in snapcraft-author, outside the analysis.
- **Graphics.** On Ubuntu Core / IoT, graphical apps should follow
  `canonical/iot-example-graphical-snap`: a Wayland client running against a compositor
  such as Ubuntu Frame, with the GPU libraries coming from the content snap that matches
  the base. Today GPU use is mapped only to the `opengl` plug.

## What Changes

- **New analysis fields (schema 1.4, additive):**
  - `snap.base_reason`: where the base came from.
  - `snap.target_os`: `ubuntu` or `ubuntu-core`.
  - `snap.target_os_reason`: the evidence behind the target.
  - `apps[].extensions`: the extensions an app uses, so the decision moves into the
    analysis, where all other packaging decisions already live.
- **snap-analyzer picks the base.** In order of preference:
  1. The base of an existing `snapcraft.yaml` in the project.
  2. The Ubuntu release the project targets, from CI images, Dockerfile `FROM` lines or
     minimum library versions.
  3. `core26`.
- **snap-analyzer picks the target OS.** It uses the target snap-builder passes in, or
  else evidence in the repository (gadget or model files, Ubuntu Frame, a kiosk-style
  graphical service). The default is `ubuntu`.
- **snap-builder confirms both with the user** before the first build, on the source
  path. On the OCI path it confirms the target OS only, because the scaffold's base wins.
- **Ubuntu Core / IoT rules:** no extension other than `gpu`, strict confinement only (already true in
  practice, now enforced by the schema), and graphical apps follow the
  iot-example-graphical-snap patterns.
- **Regular Ubuntu rules:** graphical apps use an extension when one matches the toolkit
  and base, and stage the libraries otherwise.
- **snapcraft-author renders the analysis's base, extensions and graphics plumbing**
  instead of hardcoding core24 or picking extensions itself. **BREAKING** for the
  snapcraft-author spec: the "SHALL use `base: core24`" rule is replaced.

## Capabilities

### New Capabilities

_None._

### Modified Capabilities

- `snap-analyzer`: new requirements for base selection, target OS selection, and
  extensions and graphics by target. The target-architecture requirement moves to schema 1.4.
- `snap-oci-analyzer`: records the target OS and the base's source; keeps the scaffold's base.
- `snapcraft-author`: renders the analysis's base, extensions and graphics plumbing; the
  core24 rule is replaced.
- `snap-builder`: confirms base and target OS with the user; reports them.
- `pipeline-contracts`: schema version 1.4, plus two new cross-field rules (Ubuntu Core
  forbids classic confinement and any extension other than `gpu`).

## Impact

- **Skills:**
  - `snap-analyzer`: `SKILL.md` and `references/analysis-checklist.md`.
  - `snap-oci-analyzer`: `SKILL.md` and `references/analysis-output-contract.md`.
  - `snapcraft-author`: `SKILL.md`, `assets/snapcraft.yaml.template`, and
    `references/snapcraft-core24-reference.md` (renamed to `references/snapcraft-reference.md`).
  - `snap-builder`: `SKILL.md`.
- **New reference:** a summary of the iot-example-graphical-snap patterns, shared by
  snap-analyzer and snapcraft-author.
- **Schemas:** `schema/snap-analysis.schema.json` 1.4, examples, `validate_contracts.py`
  fallback checker.
- **`snap-validator`** (procedure only, no spec change): app runs are now bounded with
  `timeout`, and an Ubuntu Core graphical app that times out waiting for a Wayland
  socket in LXD counts as a devmode pass with a note, not a crash.
- **Not affected:**
  `snap-trimmer` (it already handles core20 through core26), `snap-publisher`,
  `mattermost`.
