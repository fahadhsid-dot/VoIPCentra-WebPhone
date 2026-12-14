# VoIPCentra WebPhone v3.0: safe installer

**Production mode installs a fresh WebPhone beside the existing phone without switching traffic.** This is the Linux/VICIdial WebPhone, not the VCPhone Windows softphone. Use a Git checkout at a reviewed commit. Do not run a downloaded script by itself or use the old positional domain / one-command production installer.

## Read-only modes

- `bash install.sh` or `bash install.sh --check`: inspect AGC path and lint the required PHP entry points.
- `bash install.sh --dry-run`: show the Premium target and whether it already exists. No downloads, locks, copies, chmod, DB queries or configuration writes.
- `bash install.sh --check-compatibility`: report local software and channel types; not a compatibility or call certification.
- `bash install.sh --check-vicidial`: explicitly query an existing VICIdial database using the local MySQL client. SELECT only. Not part of installation; disabled in isolated test mode.
- `bash install.sh --help`: all options. Invalid options and positional domains fail without changes.

## Production files-only install

On the VICIdial **web** server, open a trusted Git checkout pinned to a reviewed commit. Use Linux, Git, PHP CLI, Python 3, and a filesystem supporting atomic no-replace rename. Exactly one of `/srv/www/htdocs/agc` and `/var/www/html/agc` must be present and contain `vicidial.php`. The AGC path and its ancestors must be real root-owned directories, not writable by group or others.

From that checkout, with test-mode variables unset:

```bash
bash install.sh --check
sudo bash install.sh --install-production
```

This lints the committed PHP files and installs only the web payload and license to `agc/VoIPCentra-WebPhone`. It refuses any existing destination, including a symlink. It never replaces `viciphone` or `ViciPhone`, performs no download, does not read or write the cluster database, and does not edit server configuration or restart services. No forced upgrade or automatic URL update is supported.

Before pointing any agents to the new URL, confirm HTTPS and WSS and verify that Apache, proxies and monitoring do not record SIP credentials or query strings. The legacy VICIdial launch can carry credentials in the URL even though the application requires HTTPS; TLS does not keep URLs out of local logs. Validate with a pilot account and test registration, calls and audio on the real stack. Record the current URL and scope before any manual pilot change. Roll back a pilot by restoring that saved URL; keep the original phone directory intact. If no URL was changed, rollback does not require a VICIdial setting change.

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
