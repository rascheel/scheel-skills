## 1. Fixes

- [x] 1.1 snap-builder: OCI pre-flight, SSH clone fallback, project root
- [x] 1.2 snap-oci-analyzer: local analysis, annotations, base glibc, config_file method, log idiom
- [x] 1.3 snapcraft-author: hook ordering, build-fix scope, clean flags, template references
- [x] 1.4 snap-validator: devmode result, daemon check, syslog mask, incomplete diagnostic, initgroups
- [x] 1.5 Patcher: re-parse check and fallback; test

## 2. Verification

- [x] 2.1 nginx:1.27 through Phases 0–3, devmode build-fix, re-validation
- [x] 2.2 rsyslog masking measured (19/min → 0)
- [x] 2.4 Reproducibility check on nginx: 0 diffs across 5,786 entries (with --no-dereference and a metadata comparison)
- [x] 2.3 Denials no interface fixes (setgroups, dac_override): found; the contract change is proposed separately
