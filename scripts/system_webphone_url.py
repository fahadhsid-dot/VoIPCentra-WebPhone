"""Standalone VICIdial URL setup, called only by explicit production install."""
import concurrent.futures
import http.client
import ipaddress
import os
from pathlib import Path
import re
import secrets
import shutil
import socket
import ssl
import stat
import subprocess
import tempfile

URL_PATH = "/agc/VoIPCentra-WebPhone/src/viciphone.php"
APACHE_DIRS = ("/etc/apache2/sites-enabled", "/etc/apache2/vhosts.d", "/etc/httpd/conf.d")
SOCKETS = ("/run/mysqld/mysqld.sock", "/run/mysql/mysql.sock", "/run/mariadb/mariadb.sock",
           "/var/lib/mysql/mysql.sock")


def normalized_domain(value):
    value = value.lower().rstrip(".")
    if len(value) > 253 or "." not in value:
        return None
    if value.endswith((".local", ".localhost", ".lan", ".internal", ".invalid", ".test")):
        return None
    try:
        ipaddress.ip_address(value)
        return None
    except ValueError:
        pass
    if not all(re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?", p)
               for p in value.split(".")):
        return None
    return value


def domain_candidates(dirs=APACHE_DIRS):
    names = set()
    for root in dirs:
        for entry in Path(root).glob("*.conf"):
            if not entry.is_file():
                continue
            for line in entry.read_text(encoding="utf-8", errors="replace").splitlines():
                match = re.match(r'^\s*ServerName\s+"?([A-Za-z0-9.-]+)(?::443)?"?(?:\s|$)',
                                 line, re.IGNORECASE)
                if match:
                    name = normalized_domain(match.group(1))
                    if name:
                        names.add(name)
    fallback = normalized_domain(socket.getfqdn())
    if fallback:
        names.add(fallback)
    if not names or len(names) > 16:
        raise RuntimeError("Need 1–16 domain candidates from Apache ServerName / hostname; URL unchanged")
    return sorted(names)


def https_check(domain, path, expected=None):
    connection = http.client.HTTPSConnection(domain, timeout=4, context=ssl.create_default_context())
    try:
        connection.request("GET", path, headers={"Cache-Control": "no-store"})
        response = connection.getresponse()
        return response.status == 200 and (
            expected is None or response.read(len(expected) + 1) == expected)
    except (OSError, http.client.HTTPException):
        return False
    finally:
        connection.close()


def check_trusted_payload(src):
    for part in [src.parent, src]:
        entry = part.lstat()
        if not stat.S_ISDIR(entry.st_mode) or entry.st_uid != 0 or entry.st_mode & 0o022:
            raise RuntimeError("Installed WebPhone path is not a trusted directory")


def verify_domain(src, candidates):
    check_trusted_payload(src)
    token = secrets.token_hex(24).encode("ascii")
    fd, path = tempfile.mkstemp(prefix="webphone-verify-", suffix=".txt", dir=str(src))
    try:
        with os.fdopen(fd, "wb") as probe:
            probe.write(token)
            probe.flush()
            os.fchmod(probe.fileno(), 0o644)
        uri = URL_PATH.rsplit("/", 1)[0] + "/" + Path(path).name

        def matches(host):
            return https_check(host, uri, token) and https_check(host, URL_PATH)

        with concurrent.futures.ThreadPoolExecutor(max_workers=min(8, len(candidates))) as pool:
            verified = [host for host, ok in zip(candidates, pool.map(matches, candidates)) if ok]
        if len(verified) != 1:
            raise RuntimeError("HTTPS must identify exactly one domain serving this installation; URL unchanged")
        return verified[0]
    finally:
        os.unlink(path)


def read_local_db(path=Path("/etc/astguiclient.conf")):
    info = path.lstat()
    if not stat.S_ISREG(info.st_mode) or info.st_uid != 0 or info.st_mode & 0o022:
        raise RuntimeError("Expected a trusted root-owned VICIdial config")
    settings = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        match = re.match(r"^\s*VARDB_(server|database|user|pass|port)\s*=>\s*(.*?)\s*$", line)
        if match:
            if match.group(1) in settings:
                raise RuntimeError("Duplicate database option in VICIdial config")
            settings[match.group(1)] = match.group(2)
    if settings.get("server") not in ("localhost", "127.0.0.1", "::1"):
        raise RuntimeError("Remote/shared databases are not supported by auto-config; URL unchanged")
    if settings.get("port", "") not in ("", "3306"):
        raise RuntimeError("Auto-config only supports the default local database")
    for key in ("database", "user"):
        if not re.fullmatch(r"[A-Za-z0-9_.-]+", settings.get(key, "")):
            raise RuntimeError("Invalid or missing database name/user")
    if "pass" not in settings or any(ord(ch) < 32 for ch in settings["pass"]):
        raise RuntimeError("Invalid or missing database credential field")
    return settings


def quote_option(value):
    return '"' + value.replace("\\", "\\\\").replace('"', '\\"') + '"'


def build_sql(domain):
    desired = "https://" + domain + URL_PATH
    # Replace standard VICIdial phone paths, even when their old host differs.
    # No query strings, userinfo, or custom paths are eligible for replacement.
    standard = (r"^https?://[A-Za-z0-9][A-Za-z0-9.-]*(:[0-9]{1,5})?"
                r"/agc/(viciphone|ViciPhone|VoIPCentra-WebPhone)(/src)?/viciphone[.]php$")

    def sql_bytes(value):
        return "UNHEX('{}')".format(value.encode("ascii").hex())

    return """
SET SESSION lock_wait_timeout = 5;
LOCK TABLES servers READ, system_settings WRITE;
SELECT COUNT(*) INTO @servers_total FROM servers;
SELECT COUNT(*), COALESCE(MAX(webphone_url), '') INTO @settings_total, @before FROM system_settings;
SET @wanted = {wanted};
UPDATE system_settings SET webphone_url = @wanted
WHERE @servers_total = 1 AND @settings_total = 1
  AND (COALESCE(webphone_url, '') = ''
       OR (webphone_url NOT REGEXP '[[:cntrl:]]'
           AND webphone_url REGEXP {standard}));
SELECT COUNT(*), COALESCE(MAX(webphone_url), '') INTO @after_count, @after FROM system_settings;
SELECT CASE
  WHEN @servers_total <> 1 THEN 'NON_STANDALONE'
  WHEN @settings_total <> 1 OR @after_count <> 1 THEN 'SETTINGS_COUNT'
  WHEN CAST(@after AS BINARY) <> @wanted THEN 'CUSTOM_URL'
  WHEN CAST(@before AS BINARY) = @wanted THEN 'ALREADY_SET'
  ELSE 'UPDATED'
END, CASE WHEN CAST(@after AS BINARY) = @wanted AND @servers_total = 1 AND @settings_total = 1
          THEN HEX(@before) ELSE '' END;
UNLOCK TABLES;
""".format(wanted=sql_bytes(desired), standard="'" + standard + "'")


def configure(domain, settings):
    client = shutil.which("mariadb") or shutil.which("mysql")
    if not client:
        raise RuntimeError("MariaDB/MySQL client not found; URL unchanged")
    found = sorted({str(Path(path).resolve()) for path in SOCKETS if Path(path).is_socket()})
    if len(found) != 1:
        raise RuntimeError("Expected exactly one standard local database socket; URL unchanged")
    with tempfile.NamedTemporaryFile(mode="w", prefix="voipcentra-db-", encoding="utf-8") as opts:
        opts.write("[client]\nuser={}\npassword={}\n".format(
            quote_option(settings["user"]), quote_option(settings["pass"])))
        opts.flush()
        env = {k: v for k, v in os.environ.items() if not k.startswith("MYSQL")}
        try:
            proc = subprocess.run([client, "--defaults-file=" + opts.name, "--protocol=SOCKET",
                                   "--socket=" + found[0], "--database=" + settings["database"],
                                   "--skip-reconnect", "--batch", "--raw", "--skip-column-names",
                                   "--connect-timeout=5"], input=build_sql(domain), encoding="utf-8",
                                  stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=20, env=env)
        except subprocess.TimeoutExpired:
            raise RuntimeError("Database operation timed out; check the Webphone URL before retrying")
    if proc.returncode:
        raise RuntimeError("Database command failed; verify local VICIdial permissions and URL before retrying")
    fields = proc.stdout.rstrip("\r\n").split("\t")
    if len(fields) != 2:
        raise RuntimeError("Database result not confirmed; check the Webphone URL before retrying")
    statuses = {"NON_STANDALONE": "Expected exactly one VICIdial server row",
                "SETTINGS_COUNT": "Expected exactly one system settings row",
                "CUSTOM_URL": "Existing Webphone URL uses a nonstandard path or contains extra parameters"}
    if fields[0] in statuses:
        raise RuntimeError(statuses[fields[0]] + "; URL unchanged")
    if fields[0] not in ("UPDATED", "ALREADY_SET"):
        raise RuntimeError("Database result not confirmed; check the Webphone URL before retrying")
    previous = bytes.fromhex(fields[1]).decode("ascii")
    if fields[0] == "UPDATED":
        print("Previous Webphone URL (keep for rollback): " + (previous or "(blank)"))
    print("VERIFIED VICIDIAL WEBPHONE URL: https://" + domain + URL_PATH)
