# Building and publishing snaps in CI

Read this when the user wants CI to build, test or publish the snap. Use Canonical's own
actions: **`canonical/action-build` and `canonical/action-publish`**. The `snapcore/…`
repos with the same names are forks, even though older READMEs show them.

## GitHub Actions workflow

```yaml
name: snap
on:
  push:
    branches: [main]
  pull_request:

jobs:
  build:
    strategy:
      matrix:
        runner: [ubuntu-24.04, ubuntu-24.04-arm]   # amd64 and arm64 build natively
    runs-on: ${{ matrix.runner }}
    steps:
      - uses: actions/checkout@v4
      - uses: canonical/action-build@v1        # snapcraft in LXD; outputs the .snap path
        id: build
      - uses: actions/upload-artifact@v4
        with:
          name: snap-${{ matrix.runner }}
          path: ${{ steps.build.outputs.snap }}
      - if: github.event_name == 'push'
        uses: canonical/action-publish@v1
        env:
          SNAPCRAFT_STORE_CREDENTIALS: ${{ secrets.SNAPCRAFT_STORE_CREDENTIALS }}
        with:
          snap: ${{ steps.build.outputs.snap }}
          release: edge
```

- **`action-build` inputs:** `path` (project directory), `snapcraft-channel`,
  `snapcraft-args`, `build-info`. It builds in LXD, as the pipeline does locally.
- **Publish to `edge` (or a branch such as `latest/edge/pr-123`) only.** Promote to
  `beta`/`candidate`/`stable` by hand with snap-publisher after testing.
- **Pin actions** at `@v1` or a commit SHA, and keep Dependabot on them.
- **Pull requests** build and upload artifacts but never publish. Secrets aren't
  available to forks anyway.

## Credentials

Create a token scoped to this snap, its CI channels and upload/release only, and store it
as the repository secret `SNAPCRAFT_STORE_CREDENTIALS`:

```bash
snapcraft export-login --snaps=<snap> --channels=edge \
  --acls=package_access,package_push,package_release --expires=<YYYY-MM-DD> creds.txt
```

Never commit the file or echo the secret. Rotate it before `--expires`.

## Other architectures

- **amd64 and arm64:** native GitHub runners, as above. Check that arm64 runners are
  available for the repository's plan.
- **armhf, riscv64, ppc64el, s390x:** `snapcraft remote-build --build-for armhf,riscv64`
  builds on Launchpad, which needs a Launchpad account and uploads the source there. Or
  use the Snap Store's "build from GitHub" service.
- `platforms:` in `snapcraft.yaml` must list every architecture you publish.

## Testing in CI

`canonical/setup-lxd@v1` prepares LXD on the runner, so a job can repeat the validator's
check: install the built snap in a clean container, run each app, and fail on AppArmor
denials (see snap-validator's `references/install-and-verify.md`).

## GitLab and others

Same shape: build in a job that has LXD (or use `snapcraft --destructive-mode` only inside
a throwaway container of the snap's base release), keep `SNAPCRAFT_STORE_CREDENTIALS` in
the CI's secret store, run `snapcraft upload --release=edge <file>.snap`.
