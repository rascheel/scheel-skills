## ADDED Requirements

### Requirement: Build snaps and environment rendered as recorded
The skill SHALL render `build.build_snaps` as the part's `build-snaps:` and `build.build_environment` as its `build-environment:`, values verbatim, and MUST NOT add a toolchain or build flag the analysis doesn't list. If a build fails because one is missing, it SHALL report that the analysis should record it.

#### Scenario: Go toolchain from the analysis
- **WHEN** the analysis has `build.build_snaps: ["go/latest/stable"]`
- **THEN** the part has `build-snaps: [go/latest/stable]` and no `golang-go` build package is added
