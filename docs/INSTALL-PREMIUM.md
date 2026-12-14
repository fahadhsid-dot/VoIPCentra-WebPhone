# VoIPCentra WebPhone v3.0: safe installer

**Production mode installs a fresh WebPhone beside the existing phone without switching traffic.** This is the Linux/VICIdial WebPhone, not the VCPhone Windows softphone. Use a Git checkout at a reviewed commit. Do not run a downloaded script by itself.

## Read-only modes

- `bash install.sh` or `bash install.sh --check`: inspect AGC path and lint the required PHP entry points.
- `bash install.sh --dry-run`: show the Premium target and whether it already exists. No downloads, locks, copies, chmod, DB queries or configuration writes.
- `bash install.sh --check-compatibility`: report local software and channel types; not a compatibility or call certification.
- `bash install.sh --check-vicidial`: explicitly query an existing VICIdial database using the local MySQL client. SELECT only. Not part of installation; disabled in isolated test mode.
- `bash install.sh --help`: all options. Invalid options and positional domains fail without changes.

## Production files-only install

On the VICIdial **web** server, open a trusted Git checkout pinned to a reviewed commit. Use Linux, Git, PHP CLI, Python 3, and a filesystem supporting atomic no-replace rename. Exactly one of `/srv/www/htdocs/agc` and `/var/www/html/agc` must be present and contain `vicidial.php`. The AGC path and its ancestors must be real root-owned directories, not writable by group or others.

On a fresh checkout, run from outside the web root with test-mode variables unset:

```bash
git clone https://github.com/fahadhsid-dot/VoIPCentra-WebPhone.git VoIPCentra-WebPhone && \
cd VoIPCentra-WebPhone && \
git checkout --detach 44dd6e1e166213071bf3f34cd8887cf658d0f8f8 && \
bash install.sh --dry-run && \
sudo bash install.sh --install-production
```

This lints the committed PHP files and installs only the web payload and license to `agc/VoIPCentra-WebPhone`. It refuses any existing destination, including a symlink. It never replaces `viciphone` or `ViciPhone`, performs no download, does not read or write the cluster database, and does not edit server configuration or restart services. No forced upgrade or automatic URL update is supported.

Before pointing any agents to the new URL, confirm HTTPS and WSS and verify that Apache, proxies and monitoring do not record SIP credentials or query strings. The legacy VICIdial launch can carry credentials in the URL even though the application requires HTTPS; TLS does not keep URLs out of local logs. Validate with a pilot account and test registration, calls and audio on the real stack. Record the current URL and scope before any manual pilot change. Roll back a pilot by restoring that saved URL; keep the original phone directory intact. If no URL was changed, rollback does not require a VICIdial setting change.
