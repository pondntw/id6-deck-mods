#!/usr/bin/env python3
"""Install, check or remove the ID6 Deck Mods apps (HybridDeck, BoostDeck, WarmDeck, SportDeck).

Runs from a computer connected to a parked car over wired ENET, with temporary SSH
enabled on the NBT Evo head unit. Before anything changes, the installer checks the
head unit (QNX 6.5, approved iDrive framework pair, wide display, free connector IDs).
Every app is uploaded to a staging folder and read back byte for byte. Only then is the
old app folder moved to a backup and the new one moved into place.

    python install.py status            # read-only: checks and what is installed
    python install.py install           # install or update the apps
    python install.py restore           # undo the last install

Run "python install.py -h" for all options.
"""
import argparse
import base64
import getpass
import hashlib
import ipaddress
import json
import re
import shlex
import sys
import time
from pathlib import Path
from xml.etree import ElementTree as ET

try:
    import paramiko
except ImportError:
    sys.exit("paramiko is missing. Install it with:  python -m pip install -r requirements.txt")

ROOT = Path(__file__).resolve().parent
ID5 = "/var/opt/hmi/data/ID5"
PLUGINS = f"{ID5}/Plugins"
BACKUPS = f"{ID5}/PluginBackups"
PREFIX = "id6-deck-mods-"
DEFAULT_HOST = "169.254.199.99"
FRAMEWORK_DIRS = ("/opt/hmi/ID5/lib", "/net/hu-omap/fs/sda0/repository/istep/opt/hmi/ID5/lib",
                  "/net/hu-omap/fs/sda0/opt/hmi/ID5/lib")
FRAMEWORKS = ("libAppFramework.A.so", "libCoreFramework.A.so")
SCREEN_CMD = "LD_LIBRARY_PATH=/opt/sys/lib:/lib:/usr/lib /opt/sys/bin/LayerManagerControl get screen 0"
WIDE_DISPLAYS = {(1280, 480), (1440, 540), (1920, 720)}

APPS = {
    "HybridDeck": {"workers": ["hybriddeck-collector-qnx"], "connector": "117"},
    "BoostDeck": {"workers": ["boostdeck-collector-qnx"], "connector": "100"},
    "WarmDeck": {"workers": ["warmdeck-collector-qnx"], "connector": "115"},
    "SportDeck": {"workers": ["sportdeck-collector-qnx"], "connector": "244"},
}

# Extra apps kept only on this computer: local-apps/<App>.json next to a local-apps/<App>/ folder.
# The JSON gives "connector" and "workers", and optionally "check" (a read-only shell check on the head unit
# that prints a reason and exits non-zero to stop) and "prepare" (shell run on the head unit just before install).
LOCAL_APPS = ROOT / "local-apps"
for _cfg in sorted(LOCAL_APPS.glob("*.json")) if LOCAL_APPS.is_dir() else []:
    APPS[_cfg.stem] = dict(json.loads(_cfg.read_text()), dir=LOCAL_APPS / _cfg.stem)


def app_dir(app):
    return APPS[app].get("dir", ROOT / "apps" / app)


def app_files(app):
    return [f"{app}.manifest", f"lib{app}.so", f"{app}.xml", f"{app}_ALL_Images.zip", *APPS[app]["workers"]]


def local(app, name):
    return (app_dir(app) / name).read_bytes()


def sha256(data):
    return hashlib.sha256(data).hexdigest()


class HeadUnit:
    def __init__(self, host, fingerprint=None, show_password=False):
        self.host = host
        self.show_password = show_password
        self.transport = paramiko.Transport((host, 22))
        self.transport.start_client(timeout=15)
        key = self.transport.get_remote_server_key()
        fp = base64.b64encode(hashlib.sha256(key.asbytes()).digest()).decode().rstrip("=")
        print(f"Head unit {host}, SSH host key SHA256:{fp}")
        if fingerprint:
            if fingerprint.replace("SHA256:", "") != fp:
                raise SystemExit("The host key does not match --fingerprint. Stopping.")
        elif input("Is this your car's head unit? Type yes to continue: ").strip().lower() != "yes":
            raise SystemExit("Stopped.")
        self._login()
        self.transport.set_keepalive(15)
        self.prefix = self._find_hmi_node()

    def _login(self):
        for attempt in range(3):
            if self.show_password:
                raw = input(f"root@{self.host} password (VISIBLE, try {attempt + 1}/3): ")
            else:
                raw = getpass.getpass(f"root@{self.host} password (hidden, try {attempt + 1}/3): ")
            password = raw.replace("\x1b[200~", "").replace("\x1b[201~", "")
            password = "".join(c for c in password if c.isprintable()).strip()
            try:
                self.transport.auth_password("root", password)
                return
            except paramiko.AuthenticationException:
                print(f"  Wrong password ({len(password)} characters received). Check that the keyboard is set to English."
                      " If characters go missing, try --show-password.")
                if not self.transport.is_active():
                    self.transport = paramiko.Transport((self.host, 22))
                    self.transport.start_client(timeout=15)
            finally:
                raw = password = None
        raise SystemExit("Login failed 3 times.")

    def run(self, cmd, stdin=b"", timeout=180):
        chan = self.transport.open_session()
        chan.exec_command(cmd)
        view = memoryview(stdin)
        while view:
            view = view[chan.send(view[:32768]):]
        chan.shutdown_write()
        out, err = [], []
        deadline = time.time() + timeout
        while True:
            if chan.recv_ready():
                out.append(chan.recv(65536))
            elif chan.recv_stderr_ready():
                err.append(chan.recv_stderr(65536))
            elif chan.exit_status_ready():
                while chan.recv_ready():
                    out.append(chan.recv(65536))
                while chan.recv_stderr_ready():
                    err.append(chan.recv_stderr(65536))
                break
            elif time.time() > deadline:
                chan.close()
                raise SystemExit(f"Timed out: {cmd}")
            else:
                time.sleep(0.02)
        code = chan.recv_exit_status()
        chan.close()
        return b"".join(out), b"".join(err).decode(errors="replace"), code

    def _find_hmi_node(self):
        # On split NBT Evo units SSH lands on the Jacinto node; the HMI files live on hu-omap.
        probe = "/bin/sh -c " + shlex.quote(f"test -d {ID5} && echo ok")
        out, _, code = self.run("on -f hu-omap " + probe, timeout=30)
        if code == 0 and out.strip() == b"ok":
            return "on -f hu-omap "
        out, _, code = self.run(probe, timeout=30)
        if code == 0 and out.strip() == b"ok":
            return ""
        raise SystemExit(f"Cannot find {ID5} on the head unit. Is this an NBT Evo with ID6?")

    def sh(self, script, stdin=b"", timeout=180, check=True):
        out, err, code = self.run(self.prefix + "/bin/sh -c " + shlex.quote(script), stdin, timeout)
        if check and code != 0:
            raise SystemExit(f"Command failed ({code}): {script}\n{err}")
        return out, code

    def read(self, path):
        out, code = self.sh(f"test -f {path} && cat {path}", check=False)
        return out if code == 0 else None

    def listing(self, script):
        return self.sh(script + " 2>/dev/null; true")[0].decode(errors="replace").split()


# ------------------------------------------------------------------ checks
def check_platform(hu):
    info = hu.sh("uname -a", check=False)[0].decode(errors="replace").split()
    ok = len(info) >= 4 and info[0] == "QNX" and info[2] == "6.5.0" and info[-1] == "armle"
    return ok, " ".join(info) or "unknown"


def check_frameworks(hu):
    profiles = json.loads((ROOT / "compat" / "framework-profiles.json").read_text())
    actual = []
    for name in FRAMEWORKS:
        data = next((d for d in (hu.read(f"{base}/{name}") for base in FRAMEWORK_DIRS) if d), None)
        if data is None:
            return False, f"cannot read {name}"
        actual.append(sha256(data))
    for version, row in profiles.items():
        if not row.get("capture_only") and [row["app"], row["core"]] == actual:
            return True, f"matches the approved {version} pair"
    return False, "this iDrive framework pair is not on the approved list"


def check_display(hu, manual):
    out = hu.sh(SCREEN_CMD, check=False)[0]
    m = re.search(rb"resolution:\s*x\s*=\s*([0-9]{2,4}),\s*y\s*=\s*([0-9]{2,4})", out, re.I)
    found = (int(m.group(1)), int(m.group(2))) if m else None
    if manual:
        w, _, h = manual.partition("x")
        chosen = (int(w), int(h))
        if found and found != chosen:
            return False, f"--display {manual} differs from the detected {found[0]}x{found[1]}"
        found = chosen
    if not found:
        return False, "could not detect the display size (use --display 1280x480 if you know it)"
    label = f"{found[0]}x{found[1]}"
    if found not in WIDE_DISPLAYS:
        return False, f"{label} is not supported; these layouts need a wide 8:3 display"
    return True, label


def check_connectors(hu, apps):
    problems = []
    for path in hu.listing(f"find {PLUGINS} -name '*.manifest' -type f"):
        try:
            root = ET.fromstring(hu.read(path) or b"")
        except ET.ParseError:
            continue
        name = (root.findtext("name") or "").strip()
        conn = (root.findtext("config/dependencies/pluginAppConnector/id") or "").strip()
        for app in apps:
            if conn == APPS[app]["connector"] and (name != app or path != f"{PLUGINS}/{app}/{app}.manifest"):
                problems.append(f"connector {conn} needed by {app} is already used by {path}")
    return not problems, "; ".join(problems) or "free"


def run_checks(hu, args):
    results = [("QNX 6.5 ARM head unit", *check_platform(hu)),
               ("iDrive framework", *check_frameworks(hu)),
               ("Display", *check_display(hu, args.display)),
               ("Connector IDs", *check_connectors(hu, args.apps))]
    for app in args.apps:
        if APPS[app].get("check"):
            out, code = hu.sh(APPS[app]["check"], check=False)
            results.append((f"{app} check", code == 0, out.decode(errors="replace").strip() or "OK"))
    print("\nCompatibility checks")
    for name, ok, detail in results:
        print(f"  {'OK  ' if ok else 'FAIL'} {name}: {detail}")
    return all(ok for _, ok, _ in results)


# ------------------------------------------------------------------ commands
def app_state(hu, app):
    if hu.sh(f"test -d {PLUGINS}/{app}", check=False)[1] != 0:
        return "not installed"
    same = [hu.read(f"{PLUGINS}/{app}/{n}") == local(app, n) for n in app_files(app)]
    if all(same):
        return "installed (this version)"
    return "other version installed"


def cmd_status(hu, args):
    run_checks(hu, args)
    print("\nApps")
    for app in args.apps:
        print(f"  {app:11} {app_state(hu, app)}")
    names = sorted(hu.listing(f"ls -d {BACKUPS}/{PREFIX}2*"))
    print("\nBackups made by this installer:" if names else "\nNo backups made by this installer yet.")
    for n in names:
        print("  " + n)


def cmd_install(hu, args):
    if not run_checks(hu, args):
        if not args.force:
            raise SystemExit("\nStopped: a compatibility check failed. Nothing was changed.")
        print("\n--force given: continuing despite the failed check.")
    todo = []
    for app in args.apps:
        state = app_state(hu, app)
        print(f"{app}: {state}")
        if state != "installed (this version)" or args.reinstall:
            todo.append(app)
    if not todo:
        print("\nEverything is already installed.")
        return
    print("\nWill install: " + ", ".join(todo))
    if args.dry_run:
        print("Dry run: nothing was changed.")
        return

    for app in todo:
        if APPS[app].get("prepare"):
            hu.sh(APPS[app]["prepare"])
    stamp = time.strftime("%Y%m%d-%H%M%S")
    stage, backup = f"{ID5}/{PREFIX}stage-{stamp}", f"{BACKUPS}/{PREFIX}{stamp}"
    hu.sh(f"umask 022; mkdir -p {stage} {backup}")
    # 1. stage every app and verify it byte for byte
    for app in todo:
        live, new = f"{PLUGINS}/{app}", f"{stage}/{app}"
        hu.sh(f"umask 022; mkdir {new}")
        for name in app_files(app):
            data = local(app, name)
            mode = "755" if name in APPS[app]["workers"] else "644"
            hu.sh(f"umask 022; cat > {new}/{name}; chmod {mode} {new}/{name}", stdin=data)
            if hu.read(f"{new}/{name}") != data:
                raise SystemExit(f"Upload check failed for {app}/{name}. Nothing was changed. Staging folder: {stage}")
        # keep files the car already has that are not part of the app (for example gateway-ip.txt)
        keep = " ".join(shlex.quote(n) for n in app_files(app))
        hu.sh(f"test -d {live} || exit 0; for f in {live}/*; do n=${{f##*/}}; "
              f"case \" {keep} \" in *\" $n \"*) ;; *) test -f \"$f\" && cp -p \"$f\" {new}/ ;; esac; done")
        if args.gateway:
            hu.sh(f"umask 022; echo {args.gateway} > {new}/gateway-ip.txt")
        print(f"  staged and verified {app}")
    # 2. swap folders: old one to the backup, new one into Plugins
    hu.sh(f"mkdir -p {PLUGINS}")
    for app in todo:
        live = f"{PLUGINS}/{app}"
        script = (f"if test -d {live}; then mv {live} {backup}/{app} || exit 1; else : > {backup}/{app}.absent; fi; "
                  f"if ! mv {stage}/{app} {live}; then test -d {backup}/{app} && mv {backup}/{app} {live}; exit 1; fi")
        hu.sh(script)
        ok = all(hu.read(f"{live}/{n}") == local(app, n) for n in app_files(app))
        print(f"  {'OK  ' if ok else 'FAIL'} {app} installed")
        if not ok:
            raise SystemExit(f"Live check failed. Run: python install.py restore --backup {backup}")
    hu.sh(f"rmdir {stage}", check=False)
    print(f"\nDone. Previous app folders saved on the head unit in {backup}")
    print("Restart iDrive while parked: hold the volume knob until the screen goes dark.")


def cmd_restore(hu, args):
    backup = args.backup
    if not backup:
        names = sorted(hu.listing(f"ls -d {BACKUPS}/{PREFIX}2*"))
        if not names:
            raise SystemExit("No backup made by this installer was found. Use --backup <folder on the head unit>.")
        backup = names[-1]
    print(f"Restoring from {backup}")
    removed = f"{BACKUPS}/{PREFIX}removed-{time.strftime('%Y%m%d-%H%M%S')}"
    for app in args.apps:
        live = f"{PLUGINS}/{app}"
        had = hu.sh(f"test -d {backup}/{app}", check=False)[1] == 0
        absent = hu.sh(f"test -f {backup}/{app}.absent", check=False)[1] == 0
        if not (had or absent):
            continue
        action = "put back the previous version" if had else "remove (it was not installed before)"
        if args.dry_run:
            print(f"  would {action}: {app}")
            continue
        hu.sh(f"mkdir -p {removed}; if test -d {live}; then mv {live} {removed}/{app} || exit 1; fi")
        if had:
            hu.sh(f"mv {backup}/{app} {live}")
        else:
            hu.sh(f"rm -f {backup}/{app}.absent")
        print(f"  OK   {app}: {action}")
    if not args.dry_run:
        hu.sh(f"rmdir {backup}", check=False)
        print(f"\nThe removed version is kept in {removed}")
        print("Restart iDrive while parked: hold the volume knob until the screen goes dark.")


def main():
    p = argparse.ArgumentParser(description="ID6 Deck Mods installer (HybridDeck, BoostDeck, WarmDeck, SportDeck).")
    p.add_argument("command", choices=["status", "install", "restore"])
    p.add_argument("--host", default=DEFAULT_HOST, help=f"head unit SSH address (default {DEFAULT_HOST})")
    p.add_argument("--apps", default=",".join(APPS), help="comma-separated list, e.g. WarmDeck,SportDeck")
    p.add_argument("--display", help="display size if it can't be detected, e.g. 1280x480")
    p.add_argument("--gateway", help="write this diagnostic gateway IPv4 address to each app's gateway-ip.txt")
    p.add_argument("--reinstall", action="store_true", help="install even if the same version is already installed")
    p.add_argument("--backup", help="restore: backup folder on the head unit (default: newest from this installer)")
    p.add_argument("--fingerprint", help="expected SSH host key, e.g. SHA256:abc... (skips the yes prompt)")
    p.add_argument("--show-password", action="store_true", help="show the password while typing (if hidden typing drops characters)")
    p.add_argument("--force", action="store_true", help="install even if a compatibility check fails (not recommended)")
    p.add_argument("--dry-run", action="store_true", help="show what would change without changing anything")
    args = p.parse_args()
    args.apps = [a.strip() for a in args.apps.split(",") if a.strip()]
    unknown = [a for a in args.apps if a not in APPS]
    if unknown:
        p.error(f"unknown app(s): {', '.join(unknown)}. Choose from {', '.join(APPS)}")
    if args.display and not re.fullmatch(r"[0-9]{3,4}x[0-9]{3,4}", args.display):
        p.error("--display must look like 1280x480")
    if args.gateway:
        try:
            ipaddress.IPv4Address(args.gateway)
        except ValueError:
            p.error("--gateway must be an IPv4 address")
    for app in APPS:
        for name in app_files(app):
            if not (app_dir(app) / name).is_file():
                sys.exit(f"Missing {app_dir(app) / name}. Download the whole repository.")
    hu = HeadUnit(args.host, args.fingerprint, args.show_password)
    {"status": cmd_status, "install": cmd_install, "restore": cmd_restore}[args.command](hu, args)


if __name__ == "__main__":
    main()
