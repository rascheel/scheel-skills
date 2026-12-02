## 1. Fixes

- [x] 1.1 Validator: reinstall strict, `snap debug confinement`, connect declared plugs
- [x] 1.2 Validator: time-bounded journal capture of `apparmor="DENIED"` and `type=1326`; snappy-debug from the Store
- [x] 1.3 Correct the devmode description and the interface tables against snapd source
- [x] 1.4 override-steps-guide: runtime interpreter path, INTERP-based executable filter, `CRAFT_` variables
- [x] 1.5 Add `snap-validator/references/debugging.md` and point snap-builder and SNAP_PACKAGING.md at it

## 2. Verification

- [x] 2.1 Contract self-test, patcher tests, `openspec validate --strict`
- [ ] 2.2 Run the validator on a snap with a manual-connect plug and a seccomp-denied syscall in LXD
