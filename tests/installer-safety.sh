#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
unset VOIPCENTRA_TEST_MODE VOIPCENTRA_TEST_ROOT VOIPCENTRA_LOCK_INHERITED \
    VOIPCENTRA_TEST_FAIL_ORIGINAL VOIPCENTRA_TRANSACTION_ID VOIPCENTRA_TEST_RECOVERY_ACK
roots=()
trap 'for root in "${roots[@]}"; do rm -rf -- "$root"; done' EXIT
refuse() {
    if "$@"; then
        echo "Unexpected success: $*" >&2
        exit 1
    fi
}

bash install.sh --help
for mode in --install --install-voipcentra --install-original --install-both --backup; do
    refuse bash install.sh "$mode"
done
refuse bash install.sh --misspelled
refuse bash install.sh phone.invalid
refuse bash install.sh --check extra
if printf '1\n' | bash install.sh --menu; then
    echo 'Installer menu accepted an installation without test mode' >&2
    exit 1
fi

fixture() {
    VOIPCENTRA_TEST_ROOT="$(mktemp -d /tmp/voipcentra-dual-XXXXXXXX)"
    roots+=("$VOIPCENTRA_TEST_ROOT")
    export VOIPCENTRA_TEST_MODE=1 VOIPCENTRA_TEST_ROOT
}
fixture
mkdir "$VOIPCENTRA_TEST_ROOT/viciphone"
printf 'existing\n' > "$VOIPCENTRA_TEST_ROOT/viciphone/sentinel"
before="$(find "$VOIPCENTRA_TEST_ROOT" -printf '%P %m %s\n' | sort)"
bash install.sh
bash install.sh --check
bash install.sh --dry-run
refuse bash install.sh --check-vicidial
[[ "$(find "$VOIPCENTRA_TEST_ROOT" -printf '%P %m %s\n' | sort)" == "$before" ]]
[[ "$(cat "$VOIPCENTRA_TEST_ROOT/viciphone/sentinel")" == existing ]]

target="$VOIPCENTRA_TEST_ROOT/VoIPCentra-WebPhone"
ln -s viciphone "$target"
refuse bash install.sh --install
[[ -L "$target" ]]
unlink "$target"
bash install.sh --install-voipcentra
[[ -s "$target/src/viciphone.php" ]]
[[ ! -e "$target/src/debug/viciphone_access.log" ]]
printf 'keep\n' > "$target/sentinel"
refuse bash install.sh --install
[[ "$(cat "$target/sentinel")" == keep ]]
bash install.sh --backup
tar -tzf "$VOIPCENTRA_TEST_ROOT"/.voipcentra-backup.*/VoIPCentra-WebPhone.tar.gz |
    grep -Fx 'VoIPCentra-WebPhone/sentinel'
[[ "$(cat "$VOIPCENTRA_TEST_ROOT/viciphone/sentinel")" == existing ]]
echo 'PASS: no production writes; read-only modes, no-replace install, and backup.'

if [[ "${1:-}" == --with-upstream ]]; then
    fixture
    bash install.sh --install-original
    [[ -s "$VOIPCENTRA_TEST_ROOT/ViciPhone/src/viciphone.php" ]]
    refuse bash install.sh --install-original

    fixture
    bash install.sh --install-both
    [[ -s "$VOIPCENTRA_TEST_ROOT/ViciPhone/src/viciphone.php" ]]
    [[ -s "$VOIPCENTRA_TEST_ROOT/VoIPCentra-WebPhone/src/viciphone.php" ]]
    grep -q '"current_state": "COMPLETE"' "$VOIPCENTRA_TEST_ROOT"/.voipcentra-transaction-*.json

    fixture
    set +e
    VOIPCENTRA_TEST_FAIL_ORIGINAL=1 bash install.sh --install-both
    rc=$?
    set -e
    [[ "$rc" == 77 ]]
    tx="$(cat "$VOIPCENTRA_TEST_ROOT/VoIPCentra-WebPhone/.voipcentra-transaction-id")"
    refuse bash scripts/recover-dual-install.sh "$VOIPCENTRA_TEST_ROOT" "$tx"
    VOIPCENTRA_TEST_RECOVERY_ACK=RECOVER_TEST_PREMIUM \
        bash scripts/recover-dual-install.sh "$VOIPCENTRA_TEST_ROOT" "$tx"
    [[ ! -e "$VOIPCENTRA_TEST_ROOT/VoIPCentra-WebPhone" ]]
    [[ ! -e "$VOIPCENTRA_TEST_ROOT/ViciPhone" ]]
    recovered=("$VOIPCENTRA_TEST_ROOT"/.voipcentra-recovery-*/src/viciphone.php)
    [[ "${#recovered[@]}" == 1 && -s "${recovered[0]}" ]]
    echo 'PASS: pinned Original, dual install, and journal-guarded recovery.'
fi
