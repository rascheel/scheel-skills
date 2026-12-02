## Why

Running the fixed validator on a test snap in LXD (a static probe that reads
`/proc/interrupts`, which needs manual-connect `hardware-observe`, and calls `keyctl`, which
seccomp blocks) showed:

- **Denials never reach the container's journal.** They're logged only in the LXD host's
  kernel log, tagged with the container's namespace. Reading the container's journal (the
  old and the just-fixed procedure) always came back empty, so every run would be "clean".
- **The kernel rate-limits audit messages**, and the container's own services log denials
  too; one run lost the seccomp line. The kernel reports this later as
  `kauditd_printk_skb: N callbacks suppressed`.
- **The plug-connect loop connected only the first plug**: `lxc exec` inside `while read`
  reads the rest of the list.
- **`lxc` may talk to a remote server** (here the default remote was another machine), whose
  kernel log isn't readable locally; and a default profile may lack a network device or
  mount host directories.
- **`squashfuse` needed `apt-get update`** on a fresh image, and wasn't needed at all.
- **`snap run --strace` fails inside LXD containers** ("execv failed: Permission
  denied"), unprivileged and privileged.

What worked as written: reinstalling strict, `snap debug confinement` (`strict`),
connecting the declared plug (the `/proc/interrupts` denial went away), the `type=1326`
match, and snappy-debug's suggestions when fed the host's lines (`hardware-observe`;
`keyctl` named).

## What Changes

- snap-validator reads denials from the host's kernel log, filtered to the container and
  the snap's profiles, and pipes them to snappy-debug in the container; checks the log is
  readable first; uses the local LXD server; checks the default profile; repeats runs when
  messages were suppressed; fixes the connect loop; drops `squashfuse`.
- debugging.md and install-and-verify.md say where container denials are logged, and that
  `snap run --strace` needs a VM or a real host.

## Capabilities

### Modified Capabilities
- `snap-validator`: where denials are read from, and when a run must be repeated.

## Impact

snap-validator only. No schema change (diagnostic codes are free-form).
