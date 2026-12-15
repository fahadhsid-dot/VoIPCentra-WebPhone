import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import system_webphone_url as app


class URLSetupTests(unittest.TestCase):
    def test_domain_detection(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(app.socket, "getfqdn", return_value="localhost"):
            Path(tmp, "ssl.conf").write_text('ServerName "PHONE.EXAMPLE.ORG:443"\nServerAlias other.example.org\n'
                                              'ServerName 192.0.2.1\nServerName invalid.local\n')
            self.assertEqual(app.domain_candidates([tmp]), ["phone.example.org"])
        for bad in ("https://phone.example.org", "phone.example.org/a", "a..org", "foo.-bar.org"):
            self.assertIsNone(app.normalized_domain(bad))

    def test_exact_probe_and_single_match(self):
        with tempfile.TemporaryDirectory() as tmp:
            parent = Path(tmp)
            src = parent / "src"
            src.mkdir()
            original_stat = Path.lstat

            def root_view(path):
                info = original_stat(path)
                return SimpleNamespace(st_uid=0, st_mode=info.st_mode)

            def check(host, path, expected=None):
                if host == "other.example.org":
                    return False
                if expected is None:
                    return path == app.URL_PATH
                return (src / Path(path).name).read_bytes() == expected

            with patch.object(Path, "lstat", root_view), patch.object(app, "https_check", check):
                self.assertEqual(app.verify_domain(src, ["phone.example.org", "other.example.org"]),
                                 "phone.example.org")
                with self.assertRaisesRegex(RuntimeError, "exactly one"):
                    app.verify_domain(src, ["phone.example.org", "another.example.org"])
            self.assertEqual(list(src.iterdir()), [])

    def test_http_error_or_redirect_is_refusal(self):
        response = SimpleNamespace(status=302)
        with patch.object(app.http.client, "HTTPSConnection") as conn:
            conn.return_value.getresponse.return_value = response
            self.assertFalse(app.https_check("phone.example.org", app.URL_PATH))
            self.assertIsNotNone(conn.call_args.kwargs["context"])
            conn.return_value.getresponse.side_effect = app.ssl.SSLCertVerificationError()
            self.assertFalse(app.https_check("phone.example.org", app.URL_PATH))

    def test_db_config_rejects_remote(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp, "astguiclient.conf")
            path.write_text("VARDB_server => database.example.org\n")
            info = path.lstat()
            with patch.object(Path, "lstat", return_value=SimpleNamespace(st_uid=0, st_mode=info.st_mode)):
                with self.assertRaisesRegex(RuntimeError, "Remote/shared"):
                    app.read_local_db(path)


@unittest.skipUnless(os.environ.get("WEBPHONE_FIXTURE_MYSQL_SOCKET"), "needs disposable MariaDB socket")
class DisposableDatabaseTests(unittest.TestCase):
    def test_setting_readback_and_refusals(self):
        sock = os.environ["WEBPHONE_FIXTURE_MYSQL_SOCKET"]
        # This fixture DB name is deliberately not a production DB name.
        db = "webphone_installer_fixture"
        client = os.environ.get("WEBPHONE_FIXTURE_MYSQL_CLIENT", "mariadb")

        def sql(script, database=None):
            args = [client, "--no-defaults", "--socket=" + sock, "-uroot", "--batch", "-N"]
            if database is not None:
                args.append(database)
            return subprocess.run(args, input=script, encoding="utf-8", check=True,
                                  stdout=subprocess.PIPE).stdout.strip()

        sql("CREATE DATABASE " + db)
        try:
            sql("CREATE TABLE servers (server_id INT); INSERT INTO servers VALUES (1); "
                "CREATE TABLE system_settings (webphone_url VARCHAR(255)); "
                "INSERT INTO system_settings VALUES (NULL);", db)
            with patch.object(app, "SOCKETS", (sock,)), patch.object(app.shutil, "which", return_value=client):
                settings = {"database": db, "user": "root", "pass": ""}
                app.configure("phone.example.org", settings)
                self.assertEqual(sql("SELECT webphone_url FROM system_settings", db),
                                 "https://phone.example.org" + app.URL_PATH)
                app.configure("phone.example.org", settings)
                for old in ("https://old.example.org/agc/viciphone/src/viciphone.php",
                            "http://old.example.org:80/agc/VoIPCentra-WebPhone/src/viciphone.php"):
                    sql("UPDATE system_settings SET webphone_url='{}';".format(old), db)
                    app.configure("phone.example.org", settings)
                    self.assertEqual(sql("SELECT webphone_url FROM system_settings", db),
                                     "https://phone.example.org" + app.URL_PATH)
                sql("UPDATE system_settings SET webphone_url='https://other.example.org/custom';", db)
                with self.assertRaisesRegex(RuntimeError, "nonstandard"):
                    app.configure("phone.example.org", settings)
                self.assertEqual(sql("SELECT webphone_url FROM system_settings", db),
                                 "https://other.example.org/custom")
                sql("INSERT INTO servers VALUES (2); UPDATE system_settings SET webphone_url='';", db)
                with self.assertRaisesRegex(RuntimeError, "one VICIdial server"):
                    app.configure("phone.example.org", settings)
                self.assertEqual(sql("SELECT webphone_url FROM system_settings", db), "")
                sql("DELETE FROM servers WHERE server_id=2; INSERT INTO system_settings VALUES ('');", db)
                with self.assertRaisesRegex(RuntimeError, "one system settings"):
                    app.configure("phone.example.org", settings)
        finally:
            sql("DROP DATABASE " + db)


if __name__ == "__main__":
    unittest.main()
