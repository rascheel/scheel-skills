## ADDED Requirements

### Requirement: Plugin comes only from the analysis
The skill SHALL render the part with exactly `build.plugin`, and MUST NOT switch to another plugin, including during build-fix retries. When the build fails because the plugin's default build step cannot work for the project, the skill SHALL stop and report that the analysis should move the part to `nil`, quoting the failing step, instead of rewriting the part.

#### Scenario: Plugin default build fails
- **WHEN** the analysis records `plugin: go` and the go plugin's build step fails on a custom toolchain requirement
- **THEN** the manifest still uses `plugin: go`, and the report says the analysis should use `nil` and why

#### Scenario: nil build
- **WHEN** the analysis records `plugin: nil` with the build in `build.override_build_extra`
- **THEN** the part's `override-build` runs `craftctl default` followed by those commands
