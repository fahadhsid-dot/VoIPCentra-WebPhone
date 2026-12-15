#!/usr/bin/env bash
# Run the actual root CLI in a private user/mount namespace backed by a scratch webroot.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
unset VOIPCENTRA_TEST_MODE VOIPCENTRA_TEST_ROOT
export INSTALL_FIXTURE
INSTALL_FIXTURE="$(mktemp -d)"
trap 'rm -rf -- "$INSTALL_FIXTURE"' EXIT

unshare -Urm --propagation private bash -se <<'NAMESPACE'
mount --bind "$INSTALL_FIXTURE" /var
root=/var/www/html/agc
mkdir -p "$root/viciphone"
printf '<?php // disposable VICIdial fixture\n' > "$root/vicidial.php"
printf 'old webphone\n' > "$root/viciphone/sentinel"
target="$root/VoIPCentra-WebPhone"
refuse() {
    if "$@"; then echo "Unexpected success: $*" >&2; exit 1; fi
}
bash install.sh --check
bash install.sh --dry-run
[[ ! -e "$target" ]]
VOIPCENTRA_TEST_MODE=1 VOIPCENTRA_TEST_ROOT=/tmp/voipcentra-dual-fixture \
    refuse bash install.sh --install-production-files-only
chmod g+w "$root"
refuse bash install.sh --install-production-files-only
chmod g-w "$root"
ln -s viciphone "$target"
refuse bash install.sh --install-production-files-only
[[ -L "$target" ]]
unlink "$target"

# Fail a staged PHP check and make sure no partial destination survives.
mkdir -p "$INSTALL_FIXTURE/fake-bin"
printf '#!/bin/sh\nexit 1\n' > "$INSTALL_FIXTURE/fake-bin/php"
chmod +x "$INSTALL_FIXTURE/fake-bin/php"
PATH="$INSTALL_FIXTURE/fake-bin:$PATH" refuse bash install.sh --install-production-files-only
[[ ! -e "$target" && -z "$(find "$root" -name '.voipcentra-install-*')" ]]

bash install.sh --install-production-files-only
[[ -s "$target/src/viciphone.php" && -s "$target/LICENSE" ]]
grep -F "$(git rev-parse HEAD)" "$target/SOURCE-COMMIT.txt"
[[ ! -e "$target/src/debug/viciphone_access.log" && ! -e "$target/.git" &&
   ! -e "$target/install.sh" && ! -e "$target/tests" ]]
[[ "$(stat -c '%u:%g:%a' "$target")" == "0:0:755" ]]
[[ "$(stat -c '%u:%g:%a' "$target/src/viciphone.php")" == "0:0:644" ]]
[[ "$(cat "$root/viciphone/sentinel")" == 'old webphone' ]]
refuse bash install.sh --install-production-files-only
[[ -z "$(find "$root" -name '.voipcentra-install-*')" ]]
echo 'PASS: actual production CLI, disposable webroot, rollback on failed lint, no replacement or traffic change.'
NAMESPACE
