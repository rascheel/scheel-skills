## ADDED Requirements

### Requirement: Base and target OS confirmation
After the analysis and before initial packaging, the skill SHALL ask the user once to confirm or change the analysis's `snap.base` and `snap.target_os`, showing each with its recorded reason. On the OCI path it SHALL ask about the target OS only. If the user changes a value, the skill SHALL re-run the same analyzer with the user's answer as an input and MUST NOT edit the analysis file itself. When the user's original request already names the base or the target OS, the skill SHALL pass it to the analyzer up front and not ask about it again.

#### Scenario: User accepts the recommendation
- **WHEN** the analysis recommends `core26` and `ubuntu`, and the user confirms
- **THEN** packaging starts with the analysis unchanged

#### Scenario: User changes the target
- **WHEN** the user answers that the snap is for an Ubuntu Core device
- **THEN** the analyzer is re-run with target OS `ubuntu-core` before packaging starts

#### Scenario: Request names the base
- **WHEN** the user asks to "package this as a core24 snap"
- **THEN** the analyzer receives base `core24` and the confirmation asks only about the target OS

## MODIFIED Requirements

### Requirement: Final report
The skill SHALL report:
- snap name, analyzer used, base, target OS, confinement, plugin and target architecture
- iteration counts, devmode status, store-review interfaces and reproducibility status
- the files produced
- the exact `snap connect` command for every interface with `auto_connected: false`
- every snap option with a `snap set` example (see "Snap options in the final report")
- any unresolved denials or reproducibility diffs
- for an `ubuntu-core` target, that validation ran in an LXD container and not on Ubuntu Core

#### Scenario: Store-review interface needed
- **WHEN** results list `docker-support` in `store_review_interfaces[]`
- **THEN** the report warns that the snap needs manual Snap Store review before distribution

#### Scenario: Ubuntu Core target
- **WHEN** the analysis has `snap.target_os: ubuntu-core`
- **THEN** the report says the snap was not tested on an Ubuntu Core device
