# snap-builder Specification

## Purpose
Runs the end-to-end snap pipeline (analyze, package, validate, patch, rebuild) by delegating each phase to a focused sub-agent. It owns control flow, iteration limits and the final report. It does not do analysis, packaging or validation itself.

## Requirements

### Requirement: Pre-flight checks
Before delegating any work, the skill SHALL confirm that `lxc` and `snapcraft` are installed and the working directory is not empty. It MUST stop with install instructions or an explanation if any check fails.

#### Scenario: snapcraft missing
- **WHEN** `snapcraft` is not on the PATH
- **THEN** the skill stops and tells the user to run `snap install snapcraft`

### Requirement: docker-to-snap availability on the OCI path
When the OCI path is selected, the skill SHALL ensure the `docker-to-snap` tool is available, using `docker-to-snap` from the `PATH` if present, then `./docker-to-snap`, and otherwise cloning https://github.com/canonical/docker-to-snap. It MUST stop with the git error if the clone fails, and SHALL pass the resolved path to `snap-oci-analyzer`. It MUST skip this check on the source path.

#### Scenario: Tool on the PATH
- **WHEN** the OCI path is selected and `docker-to-snap` is on the `PATH`
- **THEN** no clone is made and that path is passed to the analyzer

#### Scenario: Tool not present locally
- **WHEN** the OCI path is selected and `docker-to-snap` is on neither the `PATH` nor `./`
- **THEN** the skill clones https://github.com/canonical/docker-to-snap and passes the resulting path to the analyzer

### Requirement: Analyzer selection
The skill SHALL run exactly one analyzer per pipeline. It SHALL use `snap-oci-analyzer` when the input is a pre-extracted `config.json` and `rootfs/`, a `.tar` file, or a named image reference or Docker Hub URL, and use `snap-analyzer` otherwise. When the input is ambiguous (both kinds or neither) it MUST ask the user.

#### Scenario: Image reference in the request
- **WHEN** the user asks to package `quay.io/org/app:tag`
- **THEN** `snap-oci-analyzer` is delegated for Phase 1

#### Scenario: Plain source project
- **WHEN** the directory holds source code and no image input
- **THEN** `snap-analyzer` is delegated for Phase 1

### Requirement: Target architecture for source builds
On the source path, the skill SHALL default to the host architecture without asking, unless the request mentions cross-compilation, embedded or IoT hardware, or a specific non-host architecture, in which case it asks once. It SHALL pass the answer to `snap-analyzer`. On the OCI path it MUST skip this step.

#### Scenario: Ordinary request
- **WHEN** the user asks to "package this project as a snap" with no hardware mentioned
- **THEN** no architecture question is asked and the analyzer receives a null target

### Requirement: Clean starting state
The skill SHALL ask whether to reuse or regenerate an existing analysis file, and MUST delete any existing `snap-validation-results.json` before initial packaging and before each validation run.

#### Scenario: Stale results from an earlier run
- **WHEN** `snap-validation-results.json` exists at start
- **THEN** it is deleted before packaging begins

### Requirement: Classic snaps skip validation
If the analysis records `confinement: classic`, the skill SHALL skip the validation and patch loop and go straight to the final report. The report MUST remind the user that the snap needs manual Store approval and will not run on Ubuntu Core.

#### Scenario: Classic confirmed during analysis
- **WHEN** the analysis has `confinement: classic`
- **THEN** no validator run occurs and the final report includes both caveats

### Requirement: Result-driven loop routing
After each validation run the skill SHALL route on the results in this order:
1. Non-empty `diagnostics[]` stops the pipeline and reports them. This includes non-denial failures found while exercising the snap, such as `config-set-failed`.
2. `devmode_pass: false` sends the snap to snapcraft-author's build-fix branch.
3. `clean: true` ends the denial loop.
4. Any `fix` denial (or one without a disposition) sends the snap to snapcraft-author's patch mode.
5. Only `expected` and `investigate` denials end the loop; the final report lists both, the `investigate` ones as unresolved.

After every patch or fix it SHALL rebuild and validate again.

#### Scenario: Devmode failure
- **WHEN** results have `devmode_pass: false`
- **THEN** snapcraft-author is asked for a build fix, not a plug or layout patch, and the denial counter is not incremented

#### Scenario: Diagnostics reported
- **WHEN** results contain diagnostics
- **THEN** the pipeline stops and shows each diagnostic

#### Scenario: snap set rejected
- **WHEN** results contain a `config-set-failed` diagnostic
- **THEN** the pipeline stops, shows snapd's error, and does not send the snap to patch mode

#### Scenario: Only expected denials
- **WHEN** results have `clean: true` with two `expected` denials
- **THEN** the loop ends and the final report lists both denials with their reasons

#### Scenario: A denial to investigate
- **WHEN** results have `clean: false` with one `investigate` denial and no `fix` denial
- **THEN** the loop ends without patching and the final report lists the denial as unresolved

### Requirement: Independent iteration caps
The skill SHALL cap denial patching at 5 iterations, devmode build fixes at 3, and OCI reproducibility fixes at 3, each counted separately. Hitting a cap MUST end that loop and carry the unresolved items into the final report, not abort the pipeline.

#### Scenario: Denials persist
- **WHEN** the fifth denial patch still leaves denials
- **THEN** the loop ends and the final report lists the remaining denials with troubleshooting steps

### Requirement: OCI reproducibility loop
In OCI mode, once the denial loop is clean, the skill SHALL ask the validator for a reproducibility check. Any diffs go to snapcraft-author as override steps, after which the full denial scan runs again before reproducibility is rechecked. A clean result, or `checked: false`, ends the loop.

#### Scenario: Override fix introduces a denial
- **WHEN** a reproducibility fix is applied and the rebuilt snap triggers a new denial
- **THEN** the denial is handled by the denial loop before reproducibility is checked again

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

### Requirement: Snap options in the final report
For every snap option the final report SHALL give a `snap set` example and the validator's option check status: passed (value changed or re-applied), not run (with the reason), or failed. The report MUST NOT describe the snap as configurable through `snap set` unless `config_check` has `checked`, `set_ok` and `daemons_active` all true.

#### Scenario: Option check not run
- **WHEN** `config_check.checked` is false
- **THEN** the report lists the `snap set` keys, says they were not tested and why, and does not claim the snap is configurable

### Requirement: Failure handling
The skill MUST stop and show the error when an analyzer fails or writes invalid JSON, when OCI dependencies cannot be installed, when packaging fails after 3 build attempts, when no `.snap` exists after packaging, or when the validator does not write results.

#### Scenario: Invalid analysis
- **WHEN** the analysis file is not valid JSON
- **THEN** the pipeline stops before packaging and shows the error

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

### Requirement: OCI input needs no project files
For an image reference, the pre-flight SHALL NOT stop on an empty working directory, SHALL fetch docker-to-snap over SSH when HTTPS fails, and from Phase 2 on SHALL use `oci.docker_to_snap_output_dir` as the project root.

#### Scenario: Image reference in an empty directory
- **WHEN** the user asks to package `nginx:1.27` from an empty directory
- **THEN** the pipeline continues to the OCI analyzer
