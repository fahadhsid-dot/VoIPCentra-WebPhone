#!/usr/bin/env python3
"""Explicit, fresh WebPhone install. Never changes VICIdial configuration."""
import ctypes
import os
from pathlib import Path, PurePosixPath
import shutil
import stat
import subprocess
import sys
import tarfile
import tempfile

ROOTS = (Path("/srv/www/htdocs/agc"), Path("/var/www/html/agc"))
TARGET = "VoIPCentra-WebPhone"
REQUIRED = ("LICENSE", "src/viciphone.php", "src/vp_template.php",
            "src/https-security.php", "src/css/voipcentra.css",
            "src/images/voipcentra-logo.svg")
EXCLUDED = {"src/debug/viciphone_access.log"}


def find_webroot():
    candidates = [p for p in ROOTS if os.path.lexists(str(p))]
    if len(candidates) != 1:
        raise RuntimeError("Expected exactly one standard VICIdial AGC webroot")
    root = candidates[0]
    for path in list(reversed(root.parents)) + [root]:
        entry = path.lstat()
        if not stat.S_ISDIR(entry.st_mode) or entry.st_uid != 0 or entry.st_mode & 0o022:
            raise RuntimeError("Expected a real root-owned, non-writable webroot path: {}".format(path))
    marker = root / "vicidial.php"
    if not marker.is_file() or marker.is_symlink():
        raise RuntimeError("VICIdial agent entry point not found: {}".format(marker))
    return root


def git(source, *args):
    return subprocess.check_output(["git", "-C", str(source)] + list(args))


def stage_payload(source, commit, stage):
    archive = stage.parent / "tracked.tar"
    with archive.open("wb") as stream:
        subprocess.run(["git", "-C", str(source), "archive", commit, "LICENSE", "src"],
                       stdout=stream, check=True)
    with tarfile.open(str(archive), "r:") as package:
        for member in package:
            name = PurePosixPath(member.name)
            if (name.is_absolute() or ".." in name.parts or not name.parts or
                    (name.parts[0] != "src" and str(name) != "LICENSE")):
                raise RuntimeError("Unexpected archive path")
            if str(name) in EXCLUDED:
                continue
            path = stage.joinpath(*name.parts)
            if member.isdir():
                path.mkdir(parents=True, exist_ok=True)
            elif member.isfile():
                path.parent.mkdir(parents=True, exist_ok=True)
                with package.extractfile(member) as src, path.open("xb") as dst:
                    shutil.copyfileobj(src, dst)
            else:
                raise RuntimeError("Archive has a non-regular entry")
    for entry in REQUIRED:
        path = stage / entry
        if not path.is_file() or not path.stat().st_size:
            raise RuntimeError("Missing required release file: " + entry)
    for path in sorted(stage.rglob("*.php")):
        subprocess.run(["php", "-n", "-l", str(path)], check=True)
    (stage / "SOURCE-COMMIT.txt").write_text(
        "https://github.com/fahadhsid-dot/VoIPCentra-WebPhone/tree/" + commit + "\n",
        encoding="ascii")
    for path in stage.rglob("*"):
        path.chmod(0o755 if path.is_dir() else 0o644)
    stage.chmod(0o755)


def publish(stage, root, root_fd):
    renameat2 = getattr(ctypes.CDLL(None, use_errno=True), "renameat2", None)
    if renameat2 is None:
        raise RuntimeError("Linux atomic no-replace rename is unavailable")
    renameat2.argtypes = (ctypes.c_int, ctypes.c_char_p, ctypes.c_int,
                          ctypes.c_char_p, ctypes.c_uint)
    renameat2.restype = ctypes.c_int
    flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
    parent_fd = os.open(str(stage.parent), flags)
    try:
        if renameat2(parent_fd, os.fsencode(stage.name), root_fd, os.fsencode(TARGET), 1):
            err = ctypes.get_errno()
            raise OSError(err, os.strerror(err), str(root / TARGET))
    finally:
        os.close(parent_fd)


def main():
    if len(sys.argv) != 1:
        raise RuntimeError("Use bash install.sh --install-production (no positional arguments)")
    if os.geteuid() != 0 or os.environ.get("VOIPCENTRA_TEST_MODE") == "1":
        raise RuntimeError("Production mode requires root and must not use test mode")
    os.umask(0o077)
    source = Path(__file__).resolve().parent.parent
    for command in ("git", "php"):
        if not shutil.which(command):
            raise RuntimeError("Required command not found: " + command)
    if Path(os.fsdecode(git(source, "rev-parse", "--show-toplevel").strip())) != source:
        raise RuntimeError("Use a trusted Git checkout, not a standalone copy of the installer")
    if git(source, "status", "--porcelain", "--untracked-files=no"):
        raise RuntimeError("Tracked source changes must be committed before installation")
    commit = git(source, "rev-parse", "--verify", "HEAD^{commit}").decode("ascii").strip()
    root = find_webroot()
    target = root / TARGET
    if os.path.lexists(str(target)):
        raise RuntimeError("Destination already exists; nothing overwritten: {}".format(target))
    root_fd = os.open(str(root), os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        # The wrapper stays 0700 even after the ready-to-publish child becomes readable.
        with tempfile.TemporaryDirectory(prefix=".voipcentra-install-", dir=str(root)) as work:
            stage = Path(work) / "payload"
            stage.mkdir()
            stage_payload(source, commit, stage)
            publish(stage, root, root_fd)
    finally:
        os.close(root_fd)
    print("INSTALLED FILES ONLY: {}".format(target))
    print("SOURCE COMMIT: " + commit)
    print("No VICIdial, database, Apache, Asterisk, SIP or WebRTC settings were changed.")
    print("Before routing any agent traffic: validate HTTPS/WSS, log redaction and test calls.")
    print("Manual pilot URL: https://<your-vicidial-host>/agc/VoIPCentra-WebPhone/src/viciphone.php")


if __name__ == "__main__":
    try:
        main()
    except (OSError, RuntimeError, subprocess.SubprocessError, tarfile.TarError) as exc:
        print("INSTALL STOPPED: " + str(exc), file=sys.stderr)
        sys.exit(1)
