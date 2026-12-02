#!/usr/bin/env python3
"""Regression tests for the Snapcraft manifest patcher."""

import importlib.util
import unittest
from pathlib import Path


SCRIPT = Path(__file__).parents[1] / "scripts" / "patch_snapcraft.py"
SPEC = importlib.util.spec_from_file_location("patch_snapcraft", SCRIPT)
patch_snapcraft = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(patch_snapcraft)


class PatchOverrideStepsTests(unittest.TestCase):
    def test_new_override_steps_start_with_craftctl_default(self):
        manifest = {"parts": {"app": {"plugin": "dump"}}}

        patch_snapcraft.patch_override_steps(
            manifest,
            "app",
            ["chmod 755 $CRAFT_PART_INSTALL/usr/bin/app"],
            ["rm -f $CRAFT_PRIME/usr/share/doc/unneeded"],
        )

        part = manifest["parts"]["app"]
        self.assertTrue(part["override-build"].startswith("craftctl default\n"))
        self.assertTrue(part["override-prime"].startswith("craftctl default\n"))


if __name__ == "__main__":
    unittest.main()


class LayoutRuleTests(unittest.TestCase):
    """Layout rules follow snapd's snap/validate.go (ValidateLayoutAll, ValidateLayout)."""

    def check(self, target, source="$SNAP/x", existing=(), name="myapp"):
        return patch_snapcraft.validate_layout(target, source, existing, name)

    def assertAccepted(self, *args, **kwargs):
        self.assertEqual(self.check(*args, **kwargs), [])

    def assertRejected(self, *args, mentions=None, **kwargs):
        errors = self.check(*args, **kwargs)
        self.assertTrue(errors, f"expected {args} to be rejected")
        if mentions:
            self.assertIn(mentions, "\n".join(errors))

    def test_paths_snapd_allows_are_accepted(self):
        self.assertAccepted("/usr/lib/x86_64-linux-gnu/gtk-3.0", "$SNAP/usr/lib/x86_64-linux-gnu/gtk-3.0")
        self.assertAccepted("/usr/bin/xkbcomp", "$SNAP/usr/bin/xkbcomp")
        self.assertAccepted("/lib/x86_64-linux-gnu/foo", "$SNAP/lib/foo")
        self.assertAccepted("/etc/myapp", "$SNAP_DATA/etc/myapp")
        self.assertAccepted("/var/lib/myapp", "$SNAP_COMMON/myapp")
        self.assertAccepted("/usr/libexec/glycin-loaders", "$SNAP")

    def test_rejection_list_subtrees(self):
        for target in ["/tmp/x", "/run/x", "/var/run/x", "/home/root", "/media/x", "/var/snap/x",
                       "/var/lib/snapd/x", "/usr/lib/firmware/x", "/lib/modules/x", "/proc", "/dev/x",
                       "/boot/x", "/lost+found/x", "/sys/x"]:
            self.assertRejected(target, mentions="off-limits")

    def test_new_top_level_directory_at_any_depth(self):
        self.assertRejected("/nix/store", mentions="'/nix'")
        self.assertRejected("/data/db", mentions="'/data'")
        self.assertRejected("/docker-entrypoint-initdb.d")

    def test_whole_top_level_directory_is_rejected(self):
        self.assertRejected("/opt", mentions="whole top-level")
        self.assertAccepted("/opt/myapp", "$SNAP/opt/myapp")

    def test_other_snaps_space(self):
        self.assertRejected("/snap/other/current/x", mentions="another snap")
        self.assertAccepted("/snap/myapp/current/x", "$SNAP_DATA/x")

    def test_source_must_be_in_snap_areas(self):
        self.assertRejected("/var/lib/myapp", "$XDG_RUNTIME_DIR/myapp", mentions="must start with")
        self.assertRejected("/var/lib/myapp", "$SNAP_USER_DATA/myapp", mentions="must start with")
        self.assertRejected("/var/lib/myapp", "/opt/host", mentions="must start with")
        self.assertRejected("/var/lib/myapp", "$SNAPPY/x", mentions="must start with")

    def test_nested_layouts(self):
        self.assertRejected("/usr/share/myapp/data", existing=["/usr/share/myapp"], mentions="/usr/share/myapp")
        self.assertRejected("/usr/share/myapp", existing=["/usr/share/myapp/data"], mentions="/usr/share/myapp/data")
        self.assertAccepted("/usr/share/myapp-extra", existing=["/usr/share/myapp"])

    def test_filter_checks_against_manifest_and_earlier_entries(self):
        manifest = {"name": "myapp", "layout": {"/usr/share/myapp": {"bind": "$SNAP/usr/share/myapp"}}}
        kept = patch_snapcraft.filter_valid_layouts(
            [("/usr/share/myapp/x", "$SNAP/x"), ("/etc/a", "$SNAP/a"), ("/etc/a/b", "$SNAP/b"), ("/nix/store", "$SNAP/n")],
            manifest,
        )
        self.assertEqual(kept, [("/etc/a", "$SNAP/a")])

    def test_reapplying_an_existing_layout_is_a_noop(self):
        manifest = {
            "name": "myapp",
            "apps": {"myapp": {"command": "bin/myapp"}},
            "layout": {"/etc/myapp": {"bind": "$SNAP_DATA/etc/myapp"}},
        }
        kept = patch_snapcraft.filter_valid_layouts([("/etc/myapp", "$SNAP_DATA/etc/myapp")], manifest)
        patch_snapcraft.patch(manifest, None, [], kept)
        self.assertEqual(manifest["layout"], {"/etc/myapp": {"bind": "$SNAP_DATA/etc/myapp"}})


class CommandLineTests(unittest.TestCase):
    MANIFEST = """name: myapp
base: core26
apps:
  myapp:
    command: bin/myapp
    plugs:
      - network-bind

  daemon:
    command: bin/myapp serve
    daemon: simple
    plugs:
      - network-bind
parts:
  myapp:
    plugin: go
    source: .
"""

    def run_script(self, *args):
        import subprocess, sys, tempfile
        d = Path(tempfile.mkdtemp())
        (d / "snapcraft.yaml").write_text(self.MANIFEST)
        r = subprocess.run([sys.executable, str(SCRIPT), "--snapcraft", str(d / "snapcraft.yaml"), *args],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        return d

    def test_repeated_app_patches_every_app_with_one_backup(self):
        d = self.run_script("--app", "myapp", "--app", "daemon", "--plugs", "hardware-observe")
        out = (d / "snapcraft.yaml").read_text()
        self.assertEqual(out.count("- hardware-observe"), 2)
        self.assertEqual((d / "snapcraft.yaml.bak").read_text(), self.MANIFEST)

    def test_list_indentation_is_kept(self):
        d = self.run_script("--app", "myapp", "--plugs", "hardware-observe")
        out = (d / "snapcraft.yaml").read_text()
        self.assertIn("    plugs:\n      - network-bind\n      - hardware-observe\n", out)
        self.assertIn("    plugs:\n      - network-bind\n", out.split("  daemon:\n")[1])
        self.assertIn("      - hardware-observe\n\n  daemon:\n", out)   # blank line kept after the list

    def test_script_starting_with_blank_line_still_parses(self):
        import subprocess, sys, tempfile
        import yaml
        d = Path(tempfile.mkdtemp())
        src = ("name: t\nbase: core26\napps:\n  t:\n    command: bin/t\nparts:\n  p:\n"
               "    plugin: dump\n    source: .\n    override-build: |\n\n      ./a.sh\n      craftctl default\n")
        (d / "snapcraft.yaml").write_text(src)
        r = subprocess.run([sys.executable, str(SCRIPT), "--snapcraft", str(d / "snapcraft.yaml"),
                            "--app", "t", "--plugs", "network"], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        out = yaml.safe_load((d / "snapcraft.yaml").read_text())
        self.assertEqual(out["parts"]["p"]["override-build"], "\n./a.sh\ncraftctl default\n")
        self.assertEqual(out["apps"]["t"]["plugs"], ["network"])
