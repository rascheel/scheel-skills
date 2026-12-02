# Debugging a snap

Read this when an app fails and `snappy-debug` shows no denial for it, or when it fails
before the app even starts. Run each command where the snap is installed (inside the test
container: prefix it with `lxc exec snap-test-env --`), except the kernel log: a
container's denials are logged only in the **LXD host's** kernel log (`journalctl -k` on
the host), never in the container's journal. Commands and flags are from snapd
`master` (`cmd/snapd/cli/cmd_run.go`, `osutil/strace`, `cmd/libsnap-confine-private`).

| Symptom | Tool | What to look for |
|---|---|---|
| You want every would-be denial at once | Install with `--devmode`, run the app, then on the host `journalctl -k --since "$T" \| grep -E 'apparmor="ALLOWED"\|type=1326'` | Devmode logs each violation instead of blocking it, so one run lists them all |
| Fails with no denial: "file not found", a silent `EACCES`, a wrong path, a hang | `snap run --strace <snap>.<app>`; narrow it with `--strace="-f -e trace=%file"` | Failing calls (`ENOENT`, `EACCES`, `EPERM`) and the path each one used. Confinement stays on. Needs `sudo` and the `strace-static` snap (`snap install strace-static`) or a host `strace`. Inside an LXD container it fails with "execv failed: Permission denied" (seen in unprivileged and privileged containers), so use a VM or a real host |
| Fails before the app starts (sandbox setup, mounts, layouts) | `snap run --debug-log <snap>.<app>` | Sets `SNAPD_DEBUG=1`, which also turns on snap-confine's debug output |
| Slow start, or a hang in a wrapper or `command-chain` | `snap run --trace-exec <snap>.<app>` | Each exec in the launch chain, with timings |
| Wrong environment, or you want to try commands by hand | `snap run --shell <snap>.<app>` | `env`, `$PATH`, `$LD_LIBRARY_PATH`; run the binary yourself |
| A library isn't found | In that shell: `LD_DEBUG=libs "$SNAP/<path>/<binary>"` | Every directory searched for each library |
| "No such file or directory" although the binary exists | `readelf -lW <binary> \| grep interpreter` | An interpreter path that isn't in the installed snap (see `snapcraft-author/references/override-steps-guide.md`, interpreter patching) |
| Install, hook or connection failed | `snap changes`, then `snap tasks <id>` | The failing task and the hook's own output |
| A service won't start or keeps restarting | `snap services <snap>`, `snap logs -n 100 <snap>.<app>`, `journalctl -u snap.<snap>.<app>` | Exit status and the last lines before it stopped |
| A plug seems to have no effect | `snap connections <snap>`, `snap interface <name>` | Plugs whose Slot column is `-` aren't connected |
| Results look too clean | `snap debug confinement` (`strict`, `partial` or `none`), `snap debug sandbox-features` | Anything but `strict` means denials can't be trusted |
| You need a debugger | `snap run --gdbserver <snap>.<app>`, then attach `gdb` to the port it prints | `--gdb` is deprecated |
| The build itself is wrong | `snapcraft pack --shell-after` | What actually landed in `$CRAFT_PART_INSTALL` |

**Seccomp denials** appear as `audit: type=1326 … syscall=<number>`, without the word
"seccomp". snappy-debug names the syscall; `references/denial-to-interface.md` maps it to
an interface.

Record in the summary what the tool showed (the failing call, path or task), not just that
the app failed.
