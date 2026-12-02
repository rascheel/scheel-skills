## Context

The analyzer makes the plugin decision and snapcraft-author renders it. The analysis
already has everything a `nil` build needs: snapcraft-author emits `override-build:` as
`craftctl default` followed by `build.override_build_extra`, and `craftctl default` does
nothing under `nil`. So the policy only needs a reason field, not a new build-step field.

## Goals / Non-Goals

**Goals:** one rule every skill states the same way; a recorded, reviewable reason; no
silent plugin switches during build fixes.

**Non-Goals:**
- Multi-part analyses. The analysis still describes one build part.
- Pinning plugin behavior. Snapcraft has no per-plugin version pin, so this policy limits
  exposure rather than removing it.
- The OCI path, which always uses `dump` on the extracted rootfs.

## Decisions

### 1. "Standard build" means the plugin's default build step stays

A project uses the language plugin when both hold:
- It builds the ecosystem's standard way: `go build ./...` on a module, `cargo build`,
  `pip install .`, `npm ci && npm run build`, a CMake or Meson project with a normal
  install target.
- The recipe keeps the plugin's default build step. Settings through plugin keys
  (`build.plugin_config`, such as `go-buildtags` or `cmake-parameters`) and extra steps
  after `craftctl default` both count as keeping it.

It uses `nil` when any of these hold:
- The `override-build` would not call `craftctl default`, so the plugin's build would be
  replaced.
- The toolchain must come from somewhere other than where the plugin gets it (a vendored
  compiler, or a version the plugin can't select).
- The install layout needs most files moved after the plugin installs them.
- Several build systems run in one part.

*Alternative: nil by default, with plugins only for ecosystems that are hard to write by
hand.* Rejected by the user in favor of this rule. It keeps plugin fixes for standard
projects, and limits plugin churn to recipes that don't fight the plugin.

### 2. The reason goes in `build.plugin_reason`

The field is optional, so older analyses stay valid. Producers always write it. It's free
text, but must name the plugin and the deciding fact. `notes[]` was considered and
rejected: a dedicated field lets snap-builder and reviewers find the reason without
searching the notes.

### 3. Plugin availability depends on the base

Plugins differ between bases. Before recording a plugin, the analyzer checks
`snapcraft list-plugins --base <snap.base>`. When the plugin isn't there, it records `nil`
and says why. This matters more now that core26 is the default base.

### 4. snapcraft-author doesn't switch plugins

Switching from `go` to `nil` in the middle of a build fix would hide a decision change
inside a retry. When the plugin's default build fails for a reason only `nil` can fix,
snapcraft-author stops after the build attempts and reports it. The next step is to re-run
the analyzer, not to patch the part.

## Risks / Trade-offs

- **"Standard" is a judgment call.** The recorded reason makes it reviewable, and the
  examples in the checklist anchor it.
- **Plugin behavior can still change** for standard projects. That's the accepted cost of
  getting fixes for free. A build that breaks after a snapcraft update shows up as a build
  failure, and the report points at the plugin.
