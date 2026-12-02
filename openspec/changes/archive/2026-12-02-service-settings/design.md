## Context

The analyzer owns packaging decisions and snapcraft-author renders them. Service settings
are decisions taken from upstream evidence, so they belong in the analysis. A field per
key would add eighteen top-level app fields. One object holding snapcraft's own keys is
easier to render (copy it as-is) and to validate (snapcraft's enums and patterns).

## Goals / Non-Goals

**Goals:** upstream service behavior survives packaging; values snapcraft would reject
are caught by the contract gate; build-mechanics syntax is documented once.

**Non-Goals:**
- Desktop keys (`desktop`, `autostart`, `common-id`, `completer`, `aliases`) and Store
  metadata (`icon`, `contact`, …). (`daemon-scope` was added to `apps[].service` later,
  in the runtime-integration change, for services that need the user's session.)
- `passthrough`, `provenance`, `ua-services` (deprecated), `components` (not GA), and
  chisel slices (not in snapcraft's project model).
- Changing how the validator exercises services.

## Decisions

### 1. `apps[].service` holds snapcraft's keys, spelled as snapcraft spells them

Hyphenated names and the same value rules as snapcraft's schema. `additionalProperties:
false`, so a typo or an unsupported key fails the contract gate instead of the build. The
schema rejects `service` on an app whose `daemon` is null.

### 2. Only what upstream states

The analyzer records a key only when an upstream unit, timer, socket or documented
behavior states it, and adds a `notes[]` line naming the source. Missing keys mean
snapd's defaults. This avoids the "invented configuration" failure the app-type change
fixed for snap options.

### 3. Durations are converted to snapd's format

snapd accepts `<n>ns|us|ms|s|m`, up to five parts (`^([0-9]+(ns|us|ms|s|m)){1,5}$`), with
no hours. systemd's bare seconds (`90`), spaced values (`1min 30s`) and hours (`1h`) are
converted (`90s`, `1m30s`, `60m`). The schema enforces the pattern.

### 4. Build mechanics are reference material, not analysis fields

The source path's main part builds from the local project, so pinning matters for extra
parts snapcraft-author adds (remote helpers, vendored dependencies). `adopt-info`,
`build-environment` and `package-repositories` are syntax the author needs when the
analysis's build steps call for them. A reference section is enough.

## Risks / Trade-offs

- **Unit files can be inaccurate or distro-specific** (paths in `ExecStart=`). Only the
  directives in the mapping table are carried over; command lines still come from the
  app-type rules.
- **`timer` syntax differs from systemd's `OnCalendar=`.** The table gives the common
  conversions, and anything it can't convert is recorded in `notes[]` instead of guessed.
