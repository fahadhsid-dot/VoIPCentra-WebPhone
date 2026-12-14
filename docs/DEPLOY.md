## Credential and access logging security

VoIPCentra Premium v3.0 disables application-level debug
access logging by default in `src/viciphone.php`.

This change does not disable Apache access logs and does not
eliminate the risk of SIP credentials appearing in URLs.

The inherited ViciPhone interface accepts Base64-encoded SIP
credentials via GET or POST. Base64 is not encryption.

Before production deployment, review credential transport,
web-server request logging, HTTPS, browser access, and
VICIdial integration.

Original ViciPhone upstream files remain unmodified.

# Deployment status

A fresh, side-by-side production install is supported; the retired theme workflow is not. See
[the installer guide](INSTALL-PREMIUM.md) for read-only checks, production files-only installation,
isolated installation, and test recovery. Never replace an existing agent phone
directory or update the cluster WebPhone URL from an isolated test.

Before approving live rollout, validate TLS and WSS, microphone permission,
registration, inbound/outbound audio, mute, DTMF, transfer/conference and
reconnect on the target VICIdial/Asterisk/browser combination. Keep the old
phone and license/attribution notices intact, and record the current WebPhone
URL and rollback plan. See [AI / codec readiness](AI-CODEC-READINESS.md).
