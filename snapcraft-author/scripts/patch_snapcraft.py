#!/usr/bin/env python3
"""
patch_snapcraft.py — Adds plugs, layouts, and override steps to an existing
                     snapcraft.yaml (source-built or OCI-derived).

Usage:
    python3 scripts/patch_snapcraft.py \\
        --snapcraft snap/snapcraft.yaml \\
        --app my-app \\
        --plugs network network-bind hardware-observe \\
        --layout /var/lib/myapp '$SNAP_COMMON/myapp' \\
        --layout /usr/lib/mylib '$SNAP/lib/mylib'

    # Add override-build commands to a part (encodes rootfs modifications):
    python3 scripts/patch_snapcraft.py \\
        --snapcraft snap/snapcraft.yaml \\
        --part oci-container \\
        --override-build "patchelf --set-interpreter /snap/myapp/current/lib64/ld-linux-x86-64.so.2 \\$CRAFT_PART_INSTALL/usr/bin/myapp" \\
        --override-build "chmod 755 \\$CRAFT_PART_INSTALL/usr/bin/myapp"

Options:
    --snapcraft PATH       Path to snapcraft.yaml (auto-detected if omitted)
    --app NAME             App to add plugs to; repeat for several apps (first app if omitted)
    --plugs NAME ...       One or more snap interface names to add as plugs
    --layout PATH BIND     Add a layout entry binding PATH to BIND (repeatable)
    --part NAME            Part name to add override steps to (required with --override-*)
    --override-build CMD   Shell command to append to override-build for --part (repeatable)
    --override-prime CMD   Shell command to append to override-prime for --part (repeatable)
    --dry-run              Print the patched YAML without writing to disk
    --no-backup            Skip creating the .bak backup file

Exit codes:
    0  Success (or --dry-run completed)
    1  snapcraft.yaml not found or unreadable
    2  Named --app not found in snapcraft.yaml
    3  YAML parse error
    4  Missing required arguments (need at least --plugs, --layout, --override-build,
       or --override-prime)
    5  Named --part not found in the parts section of snapcraft.yaml
    6  --override-build or --override-prime used without --part

Layouts that snapd would reject (see validate_layout below, which mirrors
snapd's snap/validate.go) are skipped with a WARNING naming the rule, rather than
causing a hard failure. They are checked against the layouts already in the
manifest, so nested layouts are caught too.

Override steps:
    --override-build appends shell commands after craftctl default in the named
    part's override-build key.  --override-prime does the same for override-prime.
    craftctl default is inserted automatically if not already
    present.  Commands already present in the step are skipped (idempotent).

    See references/override-steps-guide.md for pattern examples covering ELF
    interpreter patching, symlink creation, permission changes, config mutations,
    and more.

WARNING: this script uses PyYAML which does not preserve comments or custom
         formatting. A .bak backup is created before writing by default.
         Use 'diff snapcraft.yaml.bak snapcraft.yaml' to review changes.
"""

import argparse
import shutil
import sys
from pathlib import Path

# ---------------------------------------------------------------------------
# YAML backend — prefer ruamel.yaml (preserves comments), fall back to PyYAML
# ---------------------------------------------------------------------------
try:
    from ruamel.yaml import YAML as _RYAML

    _ruamel_available = True

    def _load_yaml(text: str):
        ry = _RYAML()
        ry.preserve_quotes = True
        # snapcraft's usual style: "plugs:" then "  - name" (keeps diffs minimal)
        ry.indent(mapping=2, sequence=4, offset=2)
        return ry.load(text), ry

    def _dump_yaml(data, stream, backend) -> None:
        # The custom list indentation can make ruamel write a wrong block-scalar
        # indentation indicator (`|4` for a script that starts with a blank line), which
        # no longer parses. Check the styled output reads back the same as ruamel's
        # default style, and fall back to the default style when it doesn't.
        import io as _io
        styled = _io.StringIO()
        backend.dump(data, styled)
        plain_yaml = _RYAML()
        plain_yaml.preserve_quotes = True
        plain = _io.StringIO()
        plain_yaml.dump(data, plain)
        safe = _RYAML(typ="safe", pure=True)
        try:
            ok = safe.load(styled.getvalue()) == safe.load(plain.getvalue())
        except Exception:
            ok = False
        stream.write(styled.getvalue() if ok else plain.getvalue())

except ImportError:
    _ruamel_available = False
    try:
        import yaml as _pyyaml


        def _load_yaml(text: str):  # type: ignore[misc]
            return _pyyaml.safe_load(text), None

        def _dump_yaml(data, stream, backend) -> None:  # type: ignore[misc]
            _pyyaml.dump(data, stream, default_flow_style=False, allow_unicode=True, sort_keys=False)

    except ImportError:
        print(
            "ERROR: Neither ruamel.yaml nor PyYAML is installed.\n"
            "  Install one with:  pip install ruamel.yaml\n"
            "  or:                pip install pyyaml",
            file=sys.stderr,
        )
        sys.exit(1)


def _make_block_scalar(text: str):
    """
    Return *text* wrapped in a ruamel.yaml LiteralScalarString so that it is
    serialised with the ``|`` block style.  Falls back to a plain str when
    ruamel.yaml is not available (PyYAML renders multi-line strings as block
    scalars automatically when they contain newlines).
    """
    if _ruamel_available:
        from ruamel.yaml.scalarstring import LiteralScalarString
        return LiteralScalarString(text)
    return text


# ---------------------------------------------------------------------------
# Layout validation
# Source of truth: snapd snap/validate.go (ValidateLayoutAll, layoutRejectionList,
# ValidateLayout), checked against canonical/snapd master b7574cf (2026-10-15).
# The rules are restated in references/snapcraft-reference.md ("Layouts").
# ---------------------------------------------------------------------------

# snapd layoutRejectionList: nothing in or under these may be a layout target.
FORBIDDEN_LAYOUT_TARGETS: frozenset[str] = frozenset([
    "/boot",
    "/dev",
    "/home",
    "/lib/firmware",
    "/usr/lib/firmware",
    "/lib/modules",
    "/usr/lib/modules",
    "/lost+found",
    "/media",
    "/proc",
    "/run",
    "/var/run",
    "/sys",
    "/tmp",
    "/var/lib/snapd",
    "/var/snap",
])

# snapd ValidateLayoutAll: a layout may not create a new top-level directory, so its
# first path component must be one of these (the core snap's top-level directories).
ALLOWED_TOP_LEVEL_DIRS: frozenset[str] = frozenset([
    "bin", "etc", "lib", "lib64", "meta", "mnt", "opt", "root", "sbin",
    "snap", "srv", "usr", "var", "writable",
])

# snapd ValidateLayout: bind, bind-file and symlink sources must live in these areas.
ALLOWED_SOURCE_VARS: tuple[str, ...] = ("$SNAP_DATA", "$SNAP_COMMON", "$SNAP")


def _is_within(path: str, prefix: str) -> bool:
    return path == prefix or path.startswith(prefix.rstrip("/") + "/")


def validate_layout_source(source: str) -> list[str]:
    """Return violations for a bind/bind-file/symlink source (empty list = valid)."""
    for var in ALLOWED_SOURCE_VARS:
        rest = source[len(var):]
        if source.startswith(var) and (rest == "" or rest.startswith("/")):
            return []
    return [
        f"  source '{source}': must start with $SNAP, $SNAP_DATA or $SNAP_COMMON (snapd rule).\n"
        "    Layouts can only point into the snap's own areas; $SNAP_USER_DATA, $XDG_RUNTIME_DIR\n"
        "    and host paths are rejected."
    ]


def validate_layout(target: str, source: str, existing=(), snap_name: str | None = None) -> list[str]:
    """
    Return human-readable violations for one layout entry (empty list = valid).

    snapd rules:
      1. target is absolute
      2. target is not in or under FORBIDDEN_LAYOUT_TARGETS
      3. target's top-level directory is in ALLOWED_TOP_LEVEL_DIRS (at any depth)
      4. target is not under another snap's /snap/<name>
      5. target is not nested with a target in *existing* (either direction)
      6. source starts with $SNAP, $SNAP_DATA or $SNAP_COMMON
    Skills' own rule:
      7. target is not a whole top-level directory (e.g. /opt, /usr)
    """
    if not target.startswith("/"):
        return [f"  '{target}': not an absolute path — must start with '/'."]

    errors: list[str] = []
    components = [p for p in target.split("/") if p]

    off_limits = next((f for f in sorted(FORBIDDEN_LAYOUT_TARGETS) if _is_within(target, f)), None)
    if off_limits:
        # Most of these are also not allowed top-level directories; report the
        # more specific rule only.
        errors.append(
            f"  '{target}': in an off-limits area ('{off_limits}' and everything under it; snapd rule).\n"
            "    See references/layout-constraints.md (OCI) or the snapcraft reference for workarounds."
        )
    elif components and components[0] not in ALLOWED_TOP_LEVEL_DIRS:
        errors.append(
            f"  '{target}': '/{components[0]}' is not a top-level directory snapd allows a layout in\n"
            "    (a layout can't create a new top-level directory). Point the app at\n"
            "    $SNAP_COMMON/<path> or $SNAP/<path> instead."
        )
    elif len(components) == 1:
        errors.append(
            f"  '{target}': lays out a whole top-level directory, hiding the base's copy\n"
            "    (snapd allows this, but the skills don't). Lay out the subdirectory the app needs."
        )

    if len(components) >= 2 and components[0] == "snap" and components[1] != snap_name:
        errors.append(f"  '{target}': under /snap/{components[1]}, which belongs to another snap (snapd rule).")

    for other in existing:
        if other == target:
            continue
        if _is_within(target, other) or _is_within(other, target):
            errors.append(
                f"  '{target}': nested with the layout '{other}' (snapd rejects a layout underneath another)."
            )
            break

    errors += validate_layout_source(source)
    return errors


def filter_valid_layouts(layouts: list[tuple[str, str]], manifest: dict | None = None) -> list[tuple[str, str]]:
    """
    Return only the layout pairs snapd would accept, checked against the layouts
    already in *manifest* and against earlier entries in *layouts*.
    Invalid entries are printed as WARNINGs and dropped so the remaining (valid)
    entries can still be applied.
    """
    manifest = manifest or {}
    snap_name = manifest.get("name")
    existing = list((manifest.get("layout") or {}).keys())
    valid: list[tuple[str, str]] = []
    for dest, bind in layouts:
        errors = validate_layout(dest, bind, existing + [d for d, _ in valid], snap_name)
        if errors:
            print(
                f"WARNING: Skipping layout '{dest}' -> '{bind}':\n"
                + "\n".join(errors)
                + "\n  If the application lets you configure this path (e.g. via an"
                + "\n  environment variable or config file), redirect it at runtime instead:"
                + "\n    - For writable paths: point to $SNAP_COMMON/<subpath> (persists"
                + "\n      across upgrades) or $HOME/<subpath> (per-user, needs home plug)."
                + "\n    - For read-only paths shipped in the snap: point to $SNAP/<subpath>.",
                file=sys.stderr,
            )
        else:
            valid.append((dest, bind))
    return valid


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

CANDIDATE_PATHS = [
    "snapcraft.yaml",
    "snap/snapcraft.yaml",
    ".snapcraft.yaml",
]


def find_snapcraft(explicit: str | None) -> Path:
    if explicit:
        p = Path(explicit)
        if not p.is_file():
            print(f"ERROR: snapcraft.yaml not found at: {explicit}", file=sys.stderr)
            sys.exit(1)
        return p
    for candidate in CANDIDATE_PATHS:
        p = Path(candidate)
        if p.is_file():
            return p
    print(
        "ERROR: Could not find snapcraft.yaml. Tried:\n"
        + "\n".join(f"  {c}" for c in CANDIDATE_PATHS)
        + "\nPass --snapcraft <path> to specify the location.",
        file=sys.stderr,
    )
    sys.exit(1)


def ensure_list(obj, key: str) -> list:
    """Return obj[key] as a list, creating it if absent."""
    if key not in obj or obj[key] is None:
        obj[key] = []
    elif not isinstance(obj[key], list):
        # Shouldn't happen in valid snapcraft.yaml but be safe
        obj[key] = list(obj[key])
    return obj[key]


def ensure_dict(obj, key: str) -> dict:
    """Return obj[key] as a dict, creating it if absent."""
    if key not in obj or obj[key] is None:
        obj[key] = {}
    return obj[key]


# ---------------------------------------------------------------------------
# Core patch logic
# ---------------------------------------------------------------------------

def _append_keeping_trailing_comment(seq: list, item) -> None:
    """Append *item*; with ruamel, move a trailing comment or blank line off the old last item.

    ruamel attaches the blank line that follows a list to its last item, so a plain append
    would put the new item after that blank line.
    """
    seq.append(item)
    ca = getattr(seq, "ca", None)
    if ca is not None and len(seq) >= 2 and (len(seq) - 2) in ca.items:
        ca.items[len(seq) - 1] = ca.items.pop(len(seq) - 2)


def patch(data: dict, app_name: str | None, plugs: list[str], layouts: list[tuple[str, str]]) -> tuple[list[str], list[str]]:
    """
    Mutate *data* in-place, adding plugs and layout entries.

    Returns (added_plugs, added_layouts) — the items actually inserted
    (already-present items are silently skipped).
    """
    apps = data.get("apps", {})
    if not apps:
        print("ERROR: snapcraft.yaml has no 'apps' section.", file=sys.stderr)
        sys.exit(2)

    # Resolve app name
    if app_name is None:
        app_name = next(iter(apps))
        print(f"INFO: --app not specified, using first app: '{app_name}'", file=sys.stderr)
    elif app_name not in apps:
        available = ", ".join(apps.keys())
        print(
            f"ERROR: App '{app_name}' not found in snapcraft.yaml.\n"
            f"  Available apps: {available}",
            file=sys.stderr,
        )
        sys.exit(2)

    app = apps[app_name]

    # --- Add plugs ---
    added_plugs: list[str] = []
    if plugs:
        current_plugs = ensure_list(app, "plugs")
        for plug in plugs:
            if plug not in current_plugs:
                _append_keeping_trailing_comment(current_plugs, plug)
                added_plugs.append(plug)

    # --- Add layouts ---
    added_layouts: list[str] = []
    if layouts:
        top_layout = ensure_dict(data, "layout")
        for dest, bind_target in layouts:
            if dest in top_layout:
                print(f"INFO: layout '{dest}' already present — skipping.", file=sys.stderr)
            else:
                top_layout[dest] = {"bind": bind_target}
                added_layouts.append(dest)

    return added_plugs, added_layouts


# ---------------------------------------------------------------------------
# Override-step patch logic
# ---------------------------------------------------------------------------

_OVERRIDE_CTL_CALL = {
    "override-build": "craftctl default",
    "override-prime": "craftctl default",
}


def patch_override_steps(
    data: dict,
    part_name: str,
    override_build_cmds: list[str],
    override_prime_cmds: list[str],
) -> tuple[list[str], list[str]]:
    """
    Append shell commands to the override-build / override-prime keys of *part_name*.

    For each override key:
      - If the key does not exist, create it with ``craftctl default`` as the
        first line, followed by the new commands.
      - If the key already exists, ensure the ``craftctl default`` call is present as
        the first line, then append only the commands not already present.

    Returns (added_build_cmds, added_prime_cmds) — commands actually inserted.
    Commands already present in the step are silently skipped (idempotent).
    """
    parts = data.get("parts")
    if not parts:
        print("ERROR: snapcraft.yaml has no 'parts' section.", file=sys.stderr)
        sys.exit(5)

    if part_name not in parts:
        available = ", ".join(parts.keys())
        print(
            f"ERROR: Part '{part_name}' not found in snapcraft.yaml.\n"
            f"  Available parts: {available}",
            file=sys.stderr,
        )
        sys.exit(5)

    part = parts[part_name]

    def _apply(cmds: list[str], step_key: str) -> list[str]:
        """Apply *cmds* to *step_key* in *part*.  Returns commands actually added."""
        if not cmds:
            return []
        ctl_call = _OVERRIDE_CTL_CALL[step_key]
        existing_raw: str | None = part.get(step_key)

        if existing_raw is None:
            # Create fresh step: ctl call first, then all new commands.
            lines = [ctl_call] + cmds
            part[step_key] = _make_block_scalar("\n".join(lines) + "\n")
            return list(cmds)

        # Parse existing step and append missing commands.
        existing_lines = existing_raw.splitlines()
        # Ensure the lifecycle default step is the first line.
        if ctl_call not in existing_lines:
            existing_lines.insert(0, ctl_call)

        added: list[str] = []
        for cmd in cmds:
            if cmd not in existing_lines:
                existing_lines.append(cmd)
                added.append(cmd)
            else:
                print(f"INFO: override step command already present — skipping: {cmd!r}", file=sys.stderr)

        part[step_key] = _make_block_scalar("\n".join(existing_lines) + "\n")
        return added

    added_build = _apply(override_build_cmds, "override-build")
    added_prime = _apply(override_prime_cmds, "override-prime")
    return added_build, added_prime

class LayoutAction(argparse.Action):
    """Collect --layout PATH BIND pairs into a list of (path, bind) tuples."""

    def __call__(self, parser, namespace, values, option_string=None):
        items = getattr(namespace, self.dest, None) or []
        items.append(tuple(values))
        setattr(namespace, self.dest, items)


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(
        description="Patch snapcraft.yaml with OCI-derived plugs, layout entries, and override steps.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )
    p.add_argument("--snapcraft", metavar="PATH", help="Path to snapcraft.yaml (auto-detected if omitted)")
    p.add_argument("--app", metavar="NAME", action="append",
                   help="App to add plugs to; repeat for several apps (uses first app if omitted)")
    p.add_argument("--plugs", nargs="+", metavar="NAME", default=[], help="Snap interface names to add as plugs")
    p.add_argument(
        "--layout",
        nargs=2,
        metavar=("PATH", "BIND"),
        action=LayoutAction,
        dest="layouts",
        default=[],
        help="Add a layout entry: --layout /dest $SNAP/src  (repeatable)",
    )
    p.add_argument(
        "--part",
        metavar="NAME",
        help="Part name to add override steps to (required with --override-build / --override-prime)",
    )
    p.add_argument(
        "--override-build",
        metavar="CMD",
        action="append",
        dest="override_build",
        default=[],
        help="Shell command to append to override-build for --part (repeatable)",
    )
    p.add_argument(
        "--override-prime",
        metavar="CMD",
        action="append",
        dest="override_prime",
        default=[],
        help="Shell command to append to override-prime for --part (repeatable)",
    )
    p.add_argument("--dry-run", action="store_true", help="Print patched YAML without writing")
    p.add_argument("--no-backup", action="store_true", help="Skip .bak backup")
    return p.parse_args()


def main() -> None:
    args = parse_args()

    has_plugs_or_layouts = bool(args.plugs or args.layouts)
    has_override = bool(args.override_build or args.override_prime)

    if not has_plugs_or_layouts and not has_override:
        print(
            "ERROR: Provide at least one of --plugs, --layout, --override-build, or --override-prime.",
            file=sys.stderr,
        )
        sys.exit(4)

    if has_override and not args.part:
        print(
            "ERROR: --part is required when using --override-build or --override-prime.\n"
            "  Specify the snapcraft part that contains the rootfs source, e.g.:\n"
            "    --part oci-container",
            file=sys.stderr,
        )
        sys.exit(6)

    snapcraft_path = find_snapcraft(args.snapcraft)
    raw = snapcraft_path.read_text(encoding="utf-8")

    try:
        data, backend = _load_yaml(raw)
    except Exception as exc:
        print(f"ERROR: Failed to parse {snapcraft_path}: {exc}", file=sys.stderr)
        sys.exit(3)

    if not _ruamel_available:
        print(
            "WARNING: ruamel.yaml not found; using PyYAML. Comments and custom "
            "formatting will not be preserved.\n"
            "  Install ruamel.yaml for lossless editing:  pip install ruamel.yaml",
            file=sys.stderr,
        )

    # Check layouts against snapd's rules and the manifest's existing layouts —
    # invalid ones are warned and skipped.
    if args.layouts:
        args.layouts = filter_valid_layouts(args.layouts, data)

    added_plugs, added_layouts = [], []
    for i, app_name in enumerate(args.app or [None]):
        # Layouts are top-level: apply them with the first app only.
        a_plugs, a_layouts = patch(data, app_name, args.plugs, args.layouts if i == 0 else [])
        added_plugs += [p for p in a_plugs if p not in added_plugs]
        added_layouts += a_layouts
    added_build_cmds, added_prime_cmds = patch_override_steps(
        data, args.part, args.override_build, args.override_prime
    ) if has_override else ([], [])

    # Serialise
    import io
    buf = io.StringIO()
    _dump_yaml(data, buf, backend)
    patched_yaml = buf.getvalue()

    if args.dry_run:
        print(patched_yaml)
        print(f"\n# Dry run — {snapcraft_path} was NOT modified.", file=sys.stderr)
        return

    # Backup
    if not args.no_backup:
        backup = snapcraft_path.with_suffix(snapcraft_path.suffix + ".bak")
        shutil.copy2(snapcraft_path, backup)
        print(f"INFO: Backup saved to {backup}", file=sys.stderr)

    snapcraft_path.write_text(patched_yaml, encoding="utf-8")

    # Report
    print(f"SUCCESS: Patched {snapcraft_path}")
    if added_plugs:
        print(f"  Added plugs:            {', '.join(added_plugs)}")
    if added_layouts:
        print(f"  Added layouts:          {', '.join(added_layouts)}")
    if added_build_cmds:
        print(f"  Added override-build:   {len(added_build_cmds)} command(s) to part '{args.part}'")
        for cmd in added_build_cmds:
            print(f"    + {cmd}")
    if added_prime_cmds:
        print(f"  Added override-prime:   {len(added_prime_cmds)} command(s) to part '{args.part}'")
        for cmd in added_prime_cmds:
            print(f"    + {cmd}")
    skipped_plugs = [p for p in args.plugs if p not in added_plugs]
    skipped_layouts = [d for d, _ in args.layouts if d not in added_layouts]
    if skipped_plugs:
        print(f"  Already present (skipped): plugs — {', '.join(skipped_plugs)}")
    if skipped_layouts:
        print(f"  Already present (skipped): layouts — {', '.join(skipped_layouts)}")


if __name__ == "__main__":
    main()
