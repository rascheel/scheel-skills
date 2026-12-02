## Why

The skills don't agree on when to use a snapcraft language plugin:

- The snap-analyzer spec maps build files to plugins (`go.mod` → `go`) and says nothing
  about when a plugin is the wrong choice.
- The checklist says to use "whichever is cleaner for the codebase at hand".
- The snapcraft reference says to prefer language plugins.
- The snapcraft.yaml template says to prefer `nil` with explicit build steps.

Nothing records why a plugin was chosen, so a reviewer can't tell a deliberate `nil` from
a guess.

Plugins have a real trade-off:
- **For:** they pick up upstream fixes and best practices without anyone editing the recipe.
- **Against:** their behavior can change under a recipe that relied on it, and that hurts
  most when the recipe already fights the plugin.

## What Changes

- **One policy: use the plugin when the build is standard, `nil` otherwise.** The analyzer
  picks the language plugin when the project builds the ecosystem's standard way and the
  plugin's default build step can stay. Extra steps after it are fine
  (`build.override_build_extra`, run after `craftctl default`). It picks `nil` with the
  full build in `build.override_build_extra` as soon as the recipe would have to **replace**
  the plugin's build step, or override its toolchain or install layout. `dump` stays for
  prebuilt files.
- **The reason is recorded** in a new optional field `build.plugin_reason` (schema 1.5,
  additive). Examples: "go plugin: standard module layout" or "nil: vendored toolchain;
  the go plugin's build step would be replaced".
- **The plugin must exist for the chosen base.** The analyzer checks this with
  `snapcraft list-plugins --base <base>`, and falls back to `nil` with a reason when it
  doesn't.
- **snapcraft-author never switches plugins.** If a build fails because the plugin's
  default build can't work for this project, it reports that the analysis should move to
  `nil`. It doesn't rewrite the part itself.
- **The template, reference and checklist state the same policy**, and the template's
  "Prefer 'nil'" comment is removed.

## Capabilities

### New Capabilities

_None._

### Modified Capabilities

- `snap-analyzer`: the plugin-selection requirement is replaced by the standard-build
  policy with a recorded reason; the schema version moves to 1.5.
- `snap-oci-analyzer`: records `build.plugin_reason` for `dump`; schema 1.5.
- `snapcraft-author`: must not change the analysis's plugin; reports a plugin mismatch.
- `pipeline-contracts`: schema version 1.5.

## Impact

- **Skills:** `snap-analyzer` (`SKILL.md`, `references/analysis-checklist.md`),
  `snap-oci-analyzer` (`SKILL.md`, `references/analysis-output-contract.md`),
  `snapcraft-author` (`SKILL.md`, `assets/snapcraft.yaml.template`,
  `references/snapcraft-reference.md`), `snap-builder` (`SKILL.md`, schema version only).
- **Schemas:** `schema/snap-analysis.schema.json` 1.5, examples, `validate_contracts.py`
  docstring, `schema/README.md`.
- **Not affected:** `snap-validator`, `snap-trimmer`, `snap-publisher`, `mattermost`.
