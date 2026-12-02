## Context

The base and the target OS are packaging decisions. The analyzers make every packaging
decision and snapcraft-author renders them without second-guessing (snapcraft-author spec,
"Analysis is required"). Two decisions break that rule today: the base is hardcoded in
snapcraft-author, and extensions are chosen there from reference advice. This change moves
both into the analysis and adds the target OS, which the extension and graphics rules
depend on.

## Goals / Non-Goals

**Goals:**
- An evidence-based base choice with core26 as the fallback, recorded with its reason.
- An explicit target OS, confirmed by the user.
- Extension and graphics rules that follow the target OS.

**Non-Goals:**
- Changing the OCI base. The docker-to-snap scaffold still wins.
- A plugin policy. That is a separate change.
- Validator changes. Testing on an Ubuntu Core image is not in scope; the validator keeps
  testing in an LXD container whatever the target.
- `base: bare` and core20 for new snaps.

## Decisions

### 1. Base: an existing manifest, then project evidence, then core26

An existing `snapcraft.yaml` is the strongest signal: the maintainers already chose that
base. Next comes the Ubuntu release the project targets: CI runner images
(`ubuntu-24.04`), Dockerfile `FROM ubuntu:…` lines, or a minimum library version that only
one release meets. With no evidence the answer is `core26`, the current base.

The analyzer records the source in `snap.base_reason`, for example "existing
snap/snapcraft.yaml", "CI runs on ubuntu-24.04" or "default: no evidence". snap-builder
shows it when it asks the user to confirm.

*Alternative: always ask the user and skip detection.* Rejected: most users don't know
which base they need, so a recommendation with a reason makes the question easier to answer.

*Alternative: always core26.* Rejected: a project that already builds on 24.04, or ships a
core24 manifest, would be moved to a new base without anyone deciding to.

### 2. Target OS is `ubuntu` or `ubuntu-core`

Two values are enough for the rules in this change. Signals for `ubuntu-core` include:
- the user's request (snap-builder already asks about IoT hardware for the architecture)
- gadget or model assertions in the repository
- Ubuntu Frame or `ubuntu-frame` in the docs
- a graphical app that upstream runs as a full-screen service (a kiosk)

The default is `ubuntu`. The analyzer records its evidence in `snap.target_os_reason`.

*Alternative: a list of targets.* Rejected for now: a snap meant for both kinds of device
has to follow the stricter rules anyway, so `ubuntu-core` covers it. The design notes this
for the user in the confirmation question.

### 3. snap-builder confirms with one question

On the source path, snap-builder asks once after the analysis. It shows the base and the
target OS with their reasons, and asks the user to confirm or change them. If the user
changes anything, it re-runs the analyzer with the answers as inputs rather than editing
the JSON itself, because the analyzer owns those decisions. On the OCI path it asks about
the target OS only.

Asking after the analysis (not before) means the question carries a recommendation. The
architecture question stays where it is, before the analysis.

### 4. Extensions move into the analysis

`apps[].extensions` is optional, so older analyses stay valid. When it's absent, the app
uses no extensions. snapcraft-author renders exactly what the analysis lists. The schema
rejects any extension other than `gpu` when `target_os` is `ubuntu-core`.

*Why `gpu` is allowed.* Every Ubuntu Core example in `canonical/iot-example-graphical-snap`
(core24 and core26) declares `extensions: [gpu]`. It provides the base's GPU content snap
(`gpu-2404` / `gpu-2604`) and carries no desktop toolkit. The policy is about desktop
extensions, so banning `gpu` too would contradict the reference this change adopts.

On `ubuntu`, the analyzer lists an extension when one matches the toolkit and the base
(for example `gnome` for GTK on core24). Otherwise it records the libraries to stage, as today.

### 5. Graphics on Ubuntu Core follow iot-example-graphical-snap

The analyzer records the plugs and the content snap the examples use for the chosen base.
snapcraft-author renders the matching parts and wrapper. The specifics (interface and
content snap names, launcher scripts, daemon setup) go in one shared reference file built
from the examples repository, not in the specs, because they change with each base.

The reference is built from a clone of the examples repository: branches `24/main` and
`26/main` plus the per-toolkit branches. It records the commit it was built from.

### 6. Ubuntu Core forbids classic confinement in the schema

Classic snaps don't run on Ubuntu Core; snap-analyzer already warns about this. With
`target_os` in the analysis, the schema and `validate_contracts.py` can reject the
combination outright.

## Risks / Trade-offs

- **Weak evidence leads to a wrong base.** A CI image is a hint, not a requirement. The
  confirmation question and the recorded reason make the choice visible and easy to change.
- **core26 package names differ from core24.** The reference tables with names such as
  `libicu74` must stop assuming 24.04, or a core26 build fails on a missing package. Task
  3.3 makes them base-relative.
- **Extensions for core26 may lag.** If no extension exists yet for the chosen base and
  toolkit, the analyzer stages the libraries and says so in `notes[]`, instead of using an
  extension for a different base.
- **The validator tests in LXD, not on Ubuntu Core.** Denials that appear only on a Core
  device (for example a missing compositor) are not caught. The final report says so for
  `ubuntu-core` snaps.
