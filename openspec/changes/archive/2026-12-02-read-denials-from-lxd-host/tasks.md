## 1. Fixes

- [x] 1.1 Read denials from the host kernel log, filtered, piped to snappy-debug
- [x] 1.2 Readable-log check, local server, default-profile check, rate-limit rule
- [x] 1.3 Connect loop `</dev/null`; drop `squashfuse`
- [x] 1.4 Note container logging and `snap run --strace` limits in the references

## 2. Verification

- [x] 2.1 Test snap in local LXD: plug connected, seccomp denial captured twice, suggestions shown
- [ ] 2.2 A full pipeline run through snap-builder
