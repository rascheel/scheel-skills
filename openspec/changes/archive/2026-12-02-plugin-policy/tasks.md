## 1. Schema and contracts

- [x] 1.1 `schema/snap-analysis.schema.json`: add `1.5` to `schema_version`; add optional `build.plugin_reason` (string); extend the description
- [x] 1.2 `schema/examples/`: move the valid examples to `1.5` with a `build.plugin_reason`; add a `nil` source example whose full build is in `override_build_extra`
- [x] 1.3 `schema/validate_contracts.py` docstring and self-test list; `schema/README.md`
- [x] 1.4 Run `python3 schema/validate_contracts.py --self-test`, with and without `--fallback`

## 2. snap-analyzer

- [x] 2.1 `SKILL.md` Step 3: replace the plugin table with the policy (plugin when the build is standard and its default step stays; `nil` when it would be replaced or the toolchain or layout overridden; `dump` for prebuilt); check `snapcraft list-plugins --base <base>`; always write `build.plugin_reason`
- [x] 2.2 `SKILL.md` Step 6: `schema_version: "1.5"`, `build.plugin_reason` in the template and field rules; for `nil`, the whole build goes in `override_build_extra`
- [x] 2.3 `SKILL.md` Step 7: report the plugin with its reason
- [x] 2.4 `references/analysis-checklist.md` §2: replace "whichever is cleaner" with the policy and the signals that force `nil`

## 3. snap-oci-analyzer

- [x] 3.1 `SKILL.md` Phase 5 and `references/analysis-output-contract.md`: `schema_version: "1.5"`, `build.plugin_reason` for `dump`

## 4. snapcraft-author

- [x] 4.1 `SKILL.md`: `build.plugin_reason` in the field table; never switch plugins, including in build-fix retries; report a plugin mismatch instead; plugin and reason in the report
- [x] 4.2 `assets/snapcraft.yaml.template`: remove "Prefer 'nil' plugin"; state that the plugin comes from the analysis
- [x] 4.3 `references/snapcraft-reference.md`: one "Choosing a plugin" section stating the policy; align the `nil` and "Language Plugins" intros with it

## 5. snap-builder

- [x] 5.1 `SKILL.md`: schema version `1.5`; plugin reason in the final report

## 6. Specs, versions and verification

- [x] 6.1 Run `openspec validate plugin-policy --strict`, apply the deltas and archive the change
- [x] 6.2 Bump skill versions: minor for snap-analyzer and snapcraft-author, patch for snap-oci-analyzer and snap-builder
- [ ] 6.3 Hand off to the harness: `dufs`/`helix` (standard cargo) keep `rust`; a project with a vendored toolchain gets `nil` with a reason; no regressions
