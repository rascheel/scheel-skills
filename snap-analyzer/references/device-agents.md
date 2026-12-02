# Device agents: managing snaps and the device from a snap

Read this when the app manages other snaps or the device itself: it installs, refreshes
or removes snaps, applies configuration from a fleet server, reads the model or serial,
or schedules updates. Typical examples are fleet agents, OTA clients and remote-management
daemons. Facts below are from snapd `master` (`interfaces/builtin/snapd_control.go`,
`overlord/hookstate/ctlcmd/`, `features/features.go`).

## First choice: snapctl, which every snap can use

`snapctl` talks to snapd over `/run/snapd-snap.socket` and needs no interface. It covers
what most "agents" actually need about **their own** snap:

| Need | Command |
|---|---|
| Read or write own options | `snapctl get` / `set` / `unset` |
| Start, stop, restart own services | `snapctl start\|stop\|restart <snap>.<app>` |
| Check an interface is connected | `snapctl is-connected <plug>` |
| See own tracking channel | `snapctl refresh --tracking` |

Shared configuration between snaps belongs in **confdb** (see the `adopt-snapcraft-confdb`
skill), not in a privileged agent that writes other snaps' options.

## Only when it must manage other snaps or the device: snapd-control

`snapd-control` gives read/write access to `/run/snapd.socket`, the full snapd REST API
(`/v2/snaps`, `/v2/apps`, `/v2/interfaces`, `/v2/model`, …). That is effectively root
over the device's software. snapd's base declaration for the plug is
`allow-installation: false` and `deny-auto-connection: true`, so:

- **The snap can't even be installed** until the Store grants it in the snap's
  declaration. In practice that means a brand store, where the device brand approves its
  own agent, or a Store review for a widely used agent. Plan for this before writing code.
- **It never auto-connects** unless the same declaration allows it.
- The plug attribute `refresh-schedule: managed` is the supported way for an agent to take
  over **when** refreshes happen. It's the only value snapd accepts.
  ```yaml
  plugs:
    snapd-control:
      refresh-schedule: managed
  ```
- With the plug connected, the agent can also read the model (`snapctl model`).

Talk to the API with plain HTTP over the Unix socket, for example
`curl --unix-socket /run/snapd.socket http://localhost/v2/snaps`, or a client library
(Go `github.com/snapcore/snapd/client`). Long operations return a change ID: poll
`/v2/changes/<id>` and don't assume they're synchronous.

## Narrower interfaces to prefer

Use the smallest interface that does the job. All are listed in
`snap-interfaces-catalog.md`. Check auto-connection with `snap interface <name>`, because
most are manual-connect and an unattended device needs a gadget `connections:` entry or a
Store grant.

| Job | Interface |
|---|---|
| Watch refresh progress and inhibition | `snap-refresh-observe` |
| Let another snap's pending refresh proceed (`snapctl refresh --proceed`) | `snap-refresh-control` (Store-granted, like `snapd-control`) |
| Read hardware details | `hardware-observe` |
| Network configuration via netplan | `network-setup-control` (read-only: `network-setup-observe`) |
| Hostname, timezone, clock | `hostname-control`, `timezone-control`, `time-control` |
| Reboot or shut down | `shutdown` |
| Manage non-system user accounts (rare; Ubuntu Core user provisioning) | `account-control` |

## Don't

- **Don't use the `gate-auto-refresh` hook or `snapctl refresh --hold`.** The feature is
  permanently disabled in snapd and its code is being removed. Use
  `refresh-schedule: managed` for scheduling, and device-level tools (validation sets,
  the brand store) for which revisions a device may get.
- Don't plug `snapd-control` "just in case", or for something snapctl already does.
- Don't drive snapd by shelling out to the `snap` CLI from the agent. Use the REST API,
  which returns change IDs and structured errors the agent can act on.
- Don't record `snapd-control` without a `notes[]` entry naming the Store grant it needs.
