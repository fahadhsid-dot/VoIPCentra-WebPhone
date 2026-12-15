# VoIPCentra WebPhone v3.0: safe installer

**On standalone VICIdial, one command installs WebPhone and automatically sets its verified HTTPS URL.** This is the Linux/VICIdial WebPhone, not the VCPhone Windows softphone. Use a Git checkout at a reviewed commit. Do not run a downloaded script by itself.

## Read-only modes

- `bash install.sh` or `bash install.sh --check`: inspect AGC path and lint the required PHP entry points.
- `bash install.sh --dry-run`: show the Premium target and whether it already exists. No downloads, locks, copies, chmod, DB queries or configuration writes.
- `bash install.sh --check-compatibility`: report local software and channel types; not a compatibility or call certification.
- `bash install.sh --check-vicidial`: explicitly query an existing VICIdial database using the local MySQL client. SELECT only. Not part of installation; disabled in isolated test mode.
- `bash install.sh --help`: all options. Invalid options and positional domains fail without changes.

## One-command standalone install

On the VICIdial **web** server, open a trusted Git checkout pinned to a reviewed commit. Use Linux, Git, PHP CLI, Python 3, a MariaDB/MySQL client, and a filesystem supporting atomic no-replace rename. Exactly one of `/srv/www/htdocs/agc` and `/var/www/html/agc` must be present and contain `vicidial.php`. The AGC path and its ancestors must be real root-owned directories, not writable by group or others.

Use a standalone server with a local database, one VICIdial server row, one system settings row and working HTTPS. Run from outside the web root with test-mode variables unset:

```bash
git clone https://github.com/fahadhsid-dot/VoIPCentra-WebPhone.git VoIPCentra-WebPhone && \
cd VoIPCentra-WebPhone && \
git checkout --detach d65cccdbae4a621639a6b0bbb51390349538c533 && \
bash install.sh --dry-run && \
sudo bash install.sh --install-production
```

The installer checks Apache `ServerName` and the system hostname, then verifies that exactly one domain serves a short-lived proof file from this installation over trusted HTTPS and that the WebPhone endpoint responds. No domain argument is needed. It saves and reads back the global VICIdial Webphone URL only on a standalone local database. It updates an empty setting or a standard ViciPhone/WebPhone URL, including a standard URL on an old domain. A remote database, more than one server, an ambiguous domain, or an existing nonstandard URL (custom path or query parameters) stops auto-configuration.

Expected confirmation: `VERIFIED VICIDIAL WEBPHONE URL: https://…/agc/VoIPCentra-WebPhone/src/viciphone.php`. Save the previous URL printed by the installer in case you need to roll back. A failed URL check may leave the new files in place; the command can be rerun after fixing the reported condition. It will not replace any existing phone directory or restart services.

## Files-only mode for clusters or a manual pilot

From the same checkout, run `sudo bash install.sh --install-production-files-only` to install files without changing any settings. On shared production databases keep the global URL unchanged and use a scoped pilot override. Before serving agent traffic, verify HTTPS/WSS and confirm that Apache, reverse proxies and monitoring do not record SIP credentials or query strings. Test registration and calls on the target system. Roll back a pilot by restoring the saved URL or removing the pilot override.
