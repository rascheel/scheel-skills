## 1. Fixes

- [x] 1.1 snap-analyzer: toolchain table, build flags, `snapcraft plugins`, go-licenses pin and `--ignore`
- [x] 1.2 Schema: `build.build_snaps`, `build.build_environment`, invalid example, fallback support
- [x] 1.3 snapcraft-author: render both fields; correct the "plugins handle toolchain setup" claim
- [x] 1.4 snap-validator: `snap run`, exit status, `local:default`, daemon restart, settle wait

## 2. Verification

- [x] 2.1 Contract self-tests (jsonschema and fallback), patcher tests, `openspec validate --strict`
- [x] 2.2 Re-run the full pipeline on the sample Go project (clean, no manual fixes)
