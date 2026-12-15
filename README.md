# VoIPCentra WebPhone v3.0

Browser softphone for VICIdial on Linux, based on [ViciPhone](https://github.com/vicimikec/ViciPhone). This is not the VCPhone Windows desktop softphone.

## Install on your VICIdial web server

Run from a working directory **outside** the web document root. This command pins the installer revision verified in isolated Linux tests.

```bash
git clone https://github.com/fahadhsid-dot/VoIPCentra-WebPhone.git VoIPCentra-WebPhone && \
cd VoIPCentra-WebPhone && \
git checkout --detach 49d24c319e0ee71fd986810a864ff288382a8b87 && \
bash install.sh --dry-run && \
sudo bash install.sh --install-production
```

On a standalone VICIdial web server, this installs beside existing ViciPhone, detects and verifies your HTTPS domain, and saves the Webphone URL automatically. Do not run it on a shared production database. See the files-only alternative for clusters and manual pilots. See the [install and pilot guide](docs/INSTALL-PREMIUM.md) for prerequisites, the WebPhone URL, HTTPS/WSS checks and rollback. Confirm pilot calls on your setup before switching agents.

[ViciPhone upstream](https://github.com/vicimikec/ViciPhone) · [AGPL-3.0 license](LICENSE) · [VoIP Centra](https://voipcentra.net)
