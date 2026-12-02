## 1. Shared graphics reference

- [x] 1.1 Clone `canonical/iot-example-graphical-snap` and write `references/ubuntu-core-graphics.md`, covering for each base the examples support: the GPU content plug and content snap, the `wayland` plug, the compositor (Ubuntu Frame) dependency, daemon and launcher setup, and which example to copy per toolkit. Record the commit it was built from
- [x] 1.2 Put the reference in both `snap-analyzer/references/` and `snapcraft-author/references/` (skills are installed independently, so each needs its own copy) and note in each that the two must stay identical

## 2. Schema and contracts

- [x] 2.1 `schema/snap-analysis.schema.json`: add `1.4` to `schema_version`; add optional `snap.base_reason` (string), `snap.target_os` (`ubuntu` | `ubuntu-core`), `snap.target_os_reason` (string), and `apps[].extensions` (array of strings)
- [x] 2.2 Add `allOf` rules: `target_os: ubuntu-core` requires `confinement: strict`, and every app's `extensions` lists only `gpu`
- [x] 2.3 `schema/validate_contracts.py`: enforce both rules in the fallback checker
- [x] 2.4 `schema/examples/`: move the valid examples to `1.4` with the new fields (source example on `core26` with the default reason; OCI example with the scaffold reason); add an `ubuntu-core` graphical example; add invalid examples for classic on Ubuntu Core and an extension on Ubuntu Core
- [x] 2.5 Run `python3 schema/validate_contracts.py --self-test`, then the same with `--fallback`

## 3. snap-analyzer

- [x] 3.1 `SKILL.md`: add a base selection step (existing manifest → project evidence → `core26`, with the user override from snap-builder) and a target OS step; never set `build-base` unless the base is `bare`
- [x] 3.2 `SKILL.md` Step 6 output template and field rules: `schema_version: "1.4"`, `snap.base` no longer hardcoded to `core24`, the three new `snap` fields, `apps[].extensions`
- [x] 3.3 `references/analysis-checklist.md`: evidence list for the base (CI images, Dockerfile `FROM`, minimum library versions) and for Ubuntu Core; replace the GTK/Qt lines (and the `gtk-3-hermetic-extension` reference) with the target-dependent extension rule; route GPU and display use on `ubuntu-core` to the graphics reference instead of `opengl` alone
- [x] 3.4 `SKILL.md` Step 7: report base and target OS with reasons, and extensions

## 4. snap-oci-analyzer

- [x] 4.1 `SKILL.md` Phase 5 and `references/analysis-output-contract.md`: `schema_version: "1.4"`, `snap.base_reason` naming the scaffold, `snap.target_os` from snap-builder (default `ubuntu`) with its reason, no extensions on `ubuntu-core`
- [x] 4.2 Fix the stale `graphics-core22` row in `references/mount-snap-map.md` to point to the graphics reference

## 5. snapcraft-author

- [x] 5.1 `SKILL.md`: replace every "always core24" rule with "use `snap.base`"; update the description, the `snap.base` row of the field table and the rules list
- [x] 5.2 `assets/snapcraft.yaml.template`: `base:` from the analysis, remove the `build-base: core24` line
- [x] 5.3 Rename `references/snapcraft-core24-reference.md` to a base-neutral name and update every link to it. In it: remove `build-base` from the minimal example; switch `$SNAPCRAFT_PART_*`/`$SNAPCRAFT_STAGE` to `$CRAFT_*`; make the stage-packages table base-relative (drop `python3-distutils`, mark `libicu74` as 24.04-only); drop "snapcraft 8.x"
- [x] 5.4 Same reference: replace the extensions section with the target-dependent rule, and point Ubuntu Core graphics to the graphics reference
- [x] 5.5 Render `apps[].extensions` and the Ubuntu Core graphics parts from the analysis; never add an extension the analysis doesn't list
- [x] 5.6 Error table: replace "check the exact package name for Ubuntu 24.04 (Noble)" with "for the base's Ubuntu release"

## 6. snap-builder

- [x] 6.1 `SKILL.md`: after Phase 1, add the base and target OS confirmation (one question; OCI path asks target OS only; re-run the analyzer on a change; skip what the request already named)
- [x] 6.2 `SKILL.md`: pass the user's base and target OS to both analyzers
- [x] 6.3 Final report: base, target OS, and the "not tested on Ubuntu Core" note for `ubuntu-core`

## 6b. snap-validator

- [x] 6b.1 `SKILL.md` Steps 2.5 and 3.1: run apps under `timeout 20`; an Ubuntu Core graphical app timing out while waiting for Wayland is a devmode pass with a note; don't start its `daemon` service (disabled outside Core)

## 7. Specs, versions and verification

- [x] 7.1 Run `openspec validate choose-base-and-target-os --strict`, apply the deltas to `openspec/specs/` and archive the change
- [x] 7.2 Bump skill versions: minor for snap-analyzer, snap-oci-analyzer, snapcraft-author and snap-builder; patch for snap-validator
- [x] 7.3 Update the README pipeline description where it names core24
- [ ] 7.4 Hand off to the harness: a project with no base evidence builds on `core26`; a project with a core24 manifest stays on `core24`; an `ubuntu-core` GTK app builds with only the `gpu` extension and runs under Ubuntu Frame; no regressions in the existing harness set
