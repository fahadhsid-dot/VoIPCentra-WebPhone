# VoIPCentra WebPhone v3.0

Browser softphone for VICIdial on Linux, based on [ViciPhone](https://github.com/vicimikec/ViciPhone). This is not the VCPhone Windows desktop softphone.

## Install on your VICIdial web server

Run from a working directory **outside** the web document root. This command pins the installer revision verified in isolated Linux tests.

```bash
git clone https://github.com/fahadhsid-dot/VoIPCentra-WebPhone.git VoIPCentra-WebPhone && \
cd VoIPCentra-WebPhone && \
git checkout --detach 44dd6e1e166213071bf3f34cd8887cf658d0f8f8 && \
bash install.sh --dry-run && \
sudo bash install.sh --install-production
```

This installs only the new `agc/VoIPCentra-WebPhone` folder. Existing ViciPhone folders, VICIdial settings and agent traffic stay unchanged. See the [install and pilot guide](docs/INSTALL-PREMIUM.md) for prerequisites, the WebPhone URL, HTTPS/WSS checks and rollback. Confirm pilot calls on your setup before switching agents.

[ViciPhone upstream](https://github.com/vicimikec/ViciPhone) · [AGPL-3.0 license](LICENSE) · [VoIP Centra](https://voipcentra.net)
