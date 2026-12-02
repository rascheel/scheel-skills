## MODIFIED Requirements

### Requirement: Validation results file
The validator SHALL report results in `snap-validation-results.json` in the project root, conforming to `schema/snap-validation-results.schema.json`. Failures that are not confinement denials, whether found before the snap runs (such as a missing `.snap`) or while exercising it (such as a rejected `snap set`), MUST be reported as `diagnostics[]` entries with a machine-readable `code` and a human-readable `message`, and MUST NOT appear in `denials[]`. Any diagnostic MUST make `clean` false. From schema 1.3 each denial MAY carry a `disposition` (`fix`, `expected`, `investigate`) and a `reason`; `interface_suggestion` MAY be null when no interface allows the access; a denial without a disposition MUST be treated as `fix`; `clean: true` MUST allow only `expected` denials.

#### Scenario: Missing snap artifact
- **WHEN** validation runs and no `.snap` file exists
- **THEN** `snap-validation-results.json` has `clean: false`, `denials: []`, and a `diagnostics[]` entry with code `missing-snap`

#### Scenario: snap set rejected
- **WHEN** the validator runs `snap set` on a snap whose analysis records snap options and snapd rejects it
- **THEN** `snap-validation-results.json` has `clean: false` and a `diagnostics[]` entry with code `config-set-failed` whose message contains snapd's error
- **AND** the failure does not appear in `denials[]`

#### Scenario: Clean run with an expected denial
- **WHEN** results have `clean: true` and one denial with `disposition: expected`, a reason and `interface_suggestion: null`
- **THEN** the results conform to the schema
