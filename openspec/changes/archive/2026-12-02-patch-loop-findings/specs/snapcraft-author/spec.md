## ADDED Requirements

### Requirement: One patch run per denial set
When several apps need the same plug, the skill SHALL add it with one `patch_snapcraft.py` run that repeats `--app`, so the backup holds the pre-patch manifest. The patcher MUST keep the manifest's list indentation and the blank line after a patched list.

#### Scenario: Two apps miss hardware-observe
- **WHEN** `denials[]` suggests `hardware-observe` for `irqwatch` and `daemon`
- **THEN** one run with `--app irqwatch --app daemon` adds it to both, and `snapcraft.yaml.bak` equals the manifest before the run
