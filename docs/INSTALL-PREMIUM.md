# VoIPCentra WebPhone v3.0: safe installer

**Production installation is disabled.** This is the Linux/VICIdial WebPhone, not the VCPhone Windows softphone. Use a Git checkout at a reviewed commit. Do not run a downloaded script by itself or use the old positional domain / one-command production installer.

## Read-only modes

- `bash install.sh` or `bash install.sh --check`: inspect AGC path and lint the required PHP entry points.
- `bash install.sh --dry-run`: show the Premium target and whether it already exists. No downloads, locks, copies, chmod, DB queries or configuration writes.
- `bash install.sh --check-compatibility`: report local software and channel types; not a compatibility or call certification.
- `bash install.sh --check-vicidial`: explicitly query an existing VICIdial database using the local MySQL client. SELECT only. Not part of installation; disabled in isolated test mode.
- `bash install.sh --help`: all options. Invalid options and positional domains fail without changes.

## Isolated Linux fixture

Use an ordinary user, a trusted committed checkout, Bash, Git, PHP CLI, Python 3, tar, flock, and a local filesystem supporting atomic no-replace rename. Original/Both requires GitHub access for the pinned upstream commit on first fetch.

```bash
export VOIPCENTRA_TEST_ROOT="$(mktemp -d /tmp/voipcentra-dual-XXXXXXXX)"
export VOIPCENTRA_TEST_MODE=1
bash install.sh --dry-run
bash install.sh --install-voipcentra
bash install.sh --backup
```

For Original or Both, use a new empty root. The destinations are `VoIPCentra-WebPhone` and `ViciPhone` inside the test root; existing destinations are never replaced. `--backup` creates a private verified archive of the installed test Premium folder. A test lock file and, for Original/Both, a verified upstream cache may remain inside the fixture. Do not serve the fixture or use its installer as a production deployment procedure.

If a dual transaction fails after Premium and before Original, keep the journal and both paths intact. For the supported FAILED transaction shape, the existing recovery helper moves the matching Premium directory aside, without deleting it:

```bash
VOIPCENTRA_TEST_RECOVERY_ACK=RECOVER_TEST_PREMIUM \
  bash scripts/recover-dual-install.sh "$VOIPCENTRA_TEST_ROOT" "<transaction-id>"
```

Any other partial state requires manual review of the test fixture. No database settings, live WebPhone URL, Asterisk, SIP, or WebRTC configuration are written. Before a separate production release, validate credential transport and server logs, TLS/WSS, real calls and rollback on the target version, and upstream AGPL notices.
