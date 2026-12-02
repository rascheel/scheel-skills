## ADDED Requirements

### Requirement: OCI input needs no project files
For an image reference, the pre-flight SHALL NOT stop on an empty working directory, SHALL fetch docker-to-snap over SSH when HTTPS fails, and from Phase 2 on SHALL use `oci.docker_to_snap_output_dir` as the project root.

#### Scenario: Image reference in an empty directory
- **WHEN** the user asks to package `nginx:1.27` from an empty directory
- **THEN** the pipeline continues to the OCI analyzer
