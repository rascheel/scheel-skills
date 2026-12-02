## 1. Licenses

- [x] 1.1 Graphics reference: the `cleanup` part keeps `usr/share/doc/*/copyright`
- [x] 1.2 snap-analyzer Step 3: dependency-license step for Go, Rust and bundled JS

## 2. Runtime integrations

- [x] 2.1 `snap-analyzer/references/runtime-integration.md`, from snapd's base declarations
- [x] 2.2 Checklist and SKILL.md pointers; `daemon-scope` row in the unit mapping table
- [x] 2.3 Schema: `daemon-scope` in `apps[].service`; self-test

## 3. CI/CD

- [x] 3.1 `snap-publisher/references/ci-cd.md`; decision-tree entry; fix `package_upload` → `package_push`
- [x] 3.2 snap-builder final report offers CI

## 4. Verification

- [x] 4.1 `openspec validate --strict`, archive
- [ ] 4.2 Harness: a Go snap ships `usr/share/doc/<snap>/third-party`; an Ubuntu Core graphical snap keeps its copyright files
