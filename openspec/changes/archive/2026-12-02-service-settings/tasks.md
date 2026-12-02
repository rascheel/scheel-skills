## 1. Schema and contracts

- [x] 1.1 `schema/snap-analysis.schema.json`: `1.6`; optional `apps[].service` with snapcraft's keys, enums and duration pattern, `additionalProperties: false`; rule: `service` only when `daemon` is a string
- [x] 1.2 `schema/validate_contracts.py`: fallback support for `additionalProperties: false` and `pattern`; self-test entries
- [x] 1.3 Examples: valid examples to `1.6`; a service with `service` settings in the source-options example; invalid examples for an unknown key, an hours duration, and `service` on a command app
- [x] 1.4 `schema/README.md`; run the self-test with and without `--fallback`

## 2. snap-analyzer

- [x] 2.1 `references/analysis-checklist.md` §4b: the unit-directive → snap-key table with duration and timer conversions
- [x] 2.2 `SKILL.md`: field rule and template for `apps[].service`; schema `1.6`; report service settings

## 3. snap-oci-analyzer

- [x] 3.1 `SKILL.md` and `references/analysis-output-contract.md`: schema `1.6`; `StopSignal` → `service.stop-mode`

## 4. snapcraft-author

- [x] 4.1 `SKILL.md`: render `apps[].service` as-is; field table
- [x] 4.2 `references/snapcraft-reference.md`: build-mechanics section (source pinning, `source-subdir`, `build-environment`, `adopt-info`, `package-repositories`, `override-stage`), `epoch` and `components` lines, what snapcraft adds to `assumes`

## 5. snap-builder

- [x] 5.1 `SKILL.md`: schema version `1.6`

## 6. Specs, versions and verification

- [x] 6.1 Run `openspec validate service-settings --strict`, apply the deltas and archive
- [x] 6.2 Bump versions: minor for snap-analyzer and snapcraft-author, patch for snap-oci-analyzer and snap-builder
- [ ] 6.3 Hand off to the harness: a project with a bundled unit file carries its restart and stop settings into the snap; no regressions
