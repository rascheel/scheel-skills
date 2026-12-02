## MODIFIED Requirements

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
