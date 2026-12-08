#!/usr/bin/env bash
set -euo pipefail

REPO_URL="https://github.com/fahadhsid-dot/VoIPCentra-WebPhone.git"
BRANCH="v3.0"
INPUT_FQDN="${1:-}"
TMP_DIR="/tmp/voipcentra_webphone_$$"

cleanup() { rm -rf "$TMP_DIR"; }
trap cleanup EXIT

echo "=================================================="
echo "   VoIPCentra WebPhone v3.0 - One-Command Setup   "
echo "=================================================="

# 1. Root & dependency check
if [[ $EUID -ne 0 ]]; then
  echo "[ERROR] Please run this installer as root."
  exit 1
fi

for cmd in git curl; do
  if ! command -v "$cmd" >/dev/null 2>&1; then
    echo "[ERROR] Required command '$cmd' is not installed."
    exit 1
  fi
done

# 2. Auto-detect VICIdial AGC directory
if [[ -d "/srv/www/htdocs/agc" ]]; then
  AGC_DIR="/srv/www/htdocs/agc"
elif [[ -d "/var/www/html/agc" ]]; then
  AGC_DIR="/var/www/html/agc"
else
  echo "[ERROR] VICIdial agc directory not found (/srv/www/htdocs/agc or /var/www/html/agc)."
  exit 1
fi

# 3. Auto-detect Web Server user:group
if id "wwwrun" >/dev/null 2>&1; then
  WEB_OWNER="wwwrun:www"
elif id "www-data" >/dev/null 2>&1; then
  WEB_OWNER="www-data:www-data"
elif id "apache" >/dev/null 2>&1; then
  WEB_OWNER="apache:apache"
else
  WEB_OWNER="root:root"
fi

# 4. Clone VoIPCentra WebPhone v3.0
echo "[1/5] Downloading VoIPCentra WebPhone ($BRANCH)..."
git clone --quiet --depth 1 -b "$BRANCH" "$REPO_URL" "$TMP_DIR"

if [[ ! -f "$TMP_DIR/src/viciphone.php" ]]; then
  echo "[ERROR] src/viciphone.php not found in repository."
  exit 1
fi

# 5. Backup existing folder & deploy
TARGET="$AGC_DIR/viciphone"
if [[ -d "$TARGET" ]]; then
  BACKUP="${TARGET}_backup_$(date +%Y%m%d_%H%M%S)"
  echo "[2/5] Backing up existing viciphone folder -> $BACKUP"
  mv "$TARGET" "$BACKUP"
else
  echo "[2/5] Fresh installation (no existing viciphone folder)."
fi

echo "[3/5] Installing files to $TARGET..."
mkdir -p "$TARGET"
cp -a "$TMP_DIR/." "$TARGET/"
rm -rf "$TARGET/.git"

chown -R "$WEB_OWNER" "$TARGET"
find "$TARGET" -type d -exec chmod 755 {} +
find "$TARGET" -type f -exec chmod 644 {} +

# 6. Auto-detect server FQDN / SSL domain
FQDN=""
if [[ -n "$INPUT_FQDN" ]]; then
  FQDN=$(echo "$INPUT_FQDN" | sed -E 's|^https?://||; s|/.*$||' | tr -cd 'A-Za-z0-9.-')
fi

if [[ -z "$FQDN" && -d "/etc/letsencrypt/live" ]]; then
  FQDN=$(find /etc/letsencrypt/live -mindepth 1 -maxdepth 1 -type d ! -name "README" -printf "%f\n" 2>/dev/null | head -n 1 | tr -cd 'A-Za-z0-9.-' || true)
fi

if [[ -z "$FQDN" ]]; then
  FQDN=$(grep -hRiE '^[[:space:]]*ServerName[[:space:]]+' /etc/apache2/vhosts.d/ /etc/httpd/conf.d/ /etc/apache2/sites-enabled/ 2>/dev/null \
    | awk '{print $2}' | sed 's/:.*//' \
    | grep -Ev '^(localhost|example\.com|dummy-host|127\.0\.0\.1)' \
    | head -n 1 | tr -cd 'A-Za-z0-9.-' || true)
fi

if [[ -z "$FQDN" ]]; then
  HOST_FQDN=$(hostname -f 2>/dev/null || true)
  if [[ "$HOST_FQDN" == *.* && "$HOST_FQDN" != *"localhost"* && "$HOST_FQDN" != *"localdomain"* ]]; then
    FQDN=$(echo "$HOST_FQDN" | tr -cd 'A-Za-z0-9.-')
  fi
fi

if [[ -z "$FQDN" && -r /dev/tty ]]; then
  read -r -p "Enter your server FQDN (e.g. dialer.domain.com): " FQDN </dev/tty
  FQDN=$(echo "$FQDN" | sed -E 's|^https?://||; s|/.*$||' | tr -cd 'A-Za-z0-9.-')
fi

if [[ -z "$FQDN" ]]; then
  echo "[WARN] Could not auto-detect FQDN. Set this URL manually in Admin -> System Settings:"
  echo "       https://YOUR-DOMAIN/agc/viciphone/src/viciphone.php"
  exit 0
fi

WEBPHONE_URL="https://${FQDN}/agc/viciphone/src/viciphone.php"

# 7. Auto-update VICIdial System Settings -> Webphone URL
echo "[4/5] Updating VICIdial System Settings -> Webphone URL..."
MYSQL_BIN=$(command -v mysql || command -v mariadb || true)

if [[ -f "/etc/astguiclient.conf" && -n "$MYSQL_BIN" ]]; then
  get_conf() {
    grep -E "^[[:space:]]*$1[[:space:]]*=>" /etc/astguiclient.conf | head -n1 | sed -E 's/^[^=]*=>[[:space:]]*//; s/[[:space:]]*$//'
  }

  DB_HOST=$(get_conf "VARDB_server")
  DB_NAME=$(get_conf "VARDB_database")
  DB_USER=$(get_conf "VARDB_user")
  DB_PASS=$(get_conf "VARDB_pass")
  DB_PORT=$(get_conf "VARDB_port")

  DB_HOST="${DB_HOST:-localhost}"
  DB_NAME="${DB_NAME:-asterisk}"
  DB_PORT="${DB_PORT:-3306}"

  run_sql() {
    if [[ -n "$DB_PASS" ]]; then
      MYSQL_PWD="$DB_PASS" "$MYSQL_BIN" -h "$DB_HOST" -P "$DB_PORT" -u "$DB_USER" "$DB_NAME" -Nse "$1"
    else
      "$MYSQL_BIN" -h "$DB_HOST" -P "$DB_PORT" -u "$DB_USER" "$DB_NAME" -Nse "$1"
    fi
  }

  if run_sql "UPDATE system_settings SET webphone_url='${WEBPHONE_URL}';" 2>/dev/null; then
    SAVED_URL=$(run_sql "SELECT webphone_url FROM system_settings LIMIT 1;" 2>/dev/null || true)
    echo "      [OK] Database updated: $SAVED_URL"
  else
    echo "      [WARN] Could not auto-update DB. Set manually in Admin -> System Settings:"
    echo "             $WEBPHONE_URL"
  fi
else
  echo "      [WARN] /etc/astguiclient.conf or mysql client not found. Set manually:"
  echo "             $WEBPHONE_URL"
fi

# 8. Live HTTP verification
echo "[5/5] Verifying live WebPhone URL..."
HTTP_CODE=$(curl -sk -o /dev/null -w "%{http_code}" "$WEBPHONE_URL" || echo "000")
echo "      URL         : $WEBPHONE_URL"
echo "      HTTP Status : $HTTP_CODE"

if [[ "$HTTP_CODE" == "200" ]]; then
  echo "=================================================="
  echo "  SUCCESS! VoIPCentra WebPhone is installed."
  echo "  Please LOGOUT and LOGIN again on the Agent UI."
  echo "=================================================="
else
  echo "=================================================="
  echo "  [WARN] Files installed, but HTTP status is $HTTP_CODE."
  echo "  Verify SSL and DNS for $FQDN point to this server."
  echo "=================================================="
fi
