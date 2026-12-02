## Why

Not every denial is a bug: many well-behaved snaps, Canonical's included, log denials for
access they don't need, and adding a plug to silence one grants more than the app needs.
The nginx OCI run showed the cost of treating every denial as a failure: its `setgroups`
(snapd allows only `setgroups(0, …)`) and `dac_override` (left out of snapd's template on
purpose) denials don't affect nginx, yet they made the run unclean and would have sent
snap-builder through five patch rounds that add nothing. nginx's 16 workers repeating the
same denial also kept the kernel's rate limit full, so the denial check could never finish.

## What Changes

- Results schema 1.3 (additive): `disposition` (`fix`, `expected`, `investigate`) and
  `reason` per denial; `interface_suggestion` may be null; `clean: true` allows only
  `expected` denials. New valid and invalid examples; the fallback checker gains `maxItems`.
- snap-validator classifies each denial by the app's behaviour, never by whether a plug
  exists, and accepts suppressed messages when everything visible is already `expected`.
- denial-to-interface.md lists denials known to be harmless, with snapd's reasons.
- snap-builder patches only on `fix`, ends the loop when only `expected`/`investigate`
  remain, and reports both; snapcraft-author adds plugs only for `fix`.

## Capabilities

### Modified Capabilities
- `pipeline-contracts`, `snap-validator`, `snap-builder`, `snapcraft-author`

## Impact

Results schema 1.3; older results (no disposition) behave as before.
