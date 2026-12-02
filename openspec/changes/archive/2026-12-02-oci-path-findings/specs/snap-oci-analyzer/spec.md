## ADDED Requirements

### Requirement: Facts come from the image and the base snap
The skill SHALL analyze binaries itself (no external analysis skill), SHALL read the stop signal and exposed ports from umoci's `annotations`, SHALL compare the image's glibc with the base snap's (not the build host's), SHALL record a daemon that drops privileges through its own config as `system_usernames.method: config_file`, and SHALL record logs symlinked to `/dev/stdout`/`/dev/stderr` as a `config_edit` of the log settings.

#### Scenario: nginx image
- **WHEN** the image is `nginx:1.27` on core26
- **THEN** `glibc_compat` compares 2.36 with 2.43, `system_usernames.method` is `config_file`, and the log symlinks become a `config_edit`
