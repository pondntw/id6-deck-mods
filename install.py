#!/usr/bin/env python3
"""Install, check or roll back the ID6 Deck Mods (HybridDeck, BoostDeck, WarmDeck).

Runs from a computer connected to a parked car over wired ENET, with temporary SSH
enabled on the NBT Evo head unit. Every file is backed up on the head unit first, and
every upload is read back and compared before it goes live.

    python install.py status            # read-only: show what is on the car
    python install.py install           # back up, upload, verify
    python install.py restore           # put the last backup back

Run "python install.py -h" for all options.
"""
import argparse
import base64
import getpass
import hashlib
import shlex
import sys
import time
from pathlib import Path

try:
    import paramiko
except ImportError:
    sys.exit("paramiko is missing. Install it with:  python -m pip install -r requirements.txt")

ROOT = Path(__file__).resolve().parent
ID5 = "/var/opt/hmi/data/ID5"
PLUGINS = f"{ID5}/Plugins"
BACKUPS = f"{ID5}/PluginBackups"
BACKUP_PREFIX = "id6-deck-mods-"
DEFAULT_HOST = "169.254.199.99"

APPS = {
    "HybridDeck": {"worker": "hybriddeck-collector-qnx"},
    "BoostDeck": {"worker": "boostdeck-collector-qnx"},
    "WarmDeck": {"worker": "warmdeck-collector-qnx"},
}

# sha256 of the files shipped in the official ID6 Apps v0.7.6 packages.
OFFICIAL = {
    "HybridDeck/HybridDeck.xml": "1a7eade2fbdb97580acb565d1048eb6b5b649f0ddfb9e39d433a75f254d44d99",
    "HybridDeck/HybridDeck_ALL_Images.zip": "f6d0d3d7f536f961d6bca249e9a2b897217fd050ac53bfb15676245e421bb6de",
    "HybridDeck/hybriddeck-collector-qnx": "5988afa6e4faac0510ceb3dd745acd43ed2bf303b155c3f7a447e54e2c88bc9b",
    "BoostDeck/BoostDeck.xml": "ea7a9086678983037b0c69e9b0501069a7f19fc0bfc360f73a2aa9cc77b727de",
    "BoostDeck/BoostDeck_ALL_Images.zip": "2a6c603de6af4d891e72ac423b224b14456f2d8888205658eadf7558b84d70be",
    "BoostDeck/boostdeck-collector-qnx": "b38a288a887980879318652c69004451b1ff012791bc41d45a4e0db544687acf",
    "WarmDeck/WarmDeck.xml": "6ac337969c938e96f1382b47a19352dc55c755268991c6f03a017a069593ef56",
    "WarmDeck/WarmDeck_ALL_Images.zip": "9918ec0783b5443080f6b834b5a3bee41e1bf69653fce953520dd3794afcfe1c",
    "WarmDeck/warmdeck-collector-qnx": "c49d5accd27029f9b78c698b550349b3b239ba37e13449edd9054e2d3c0d384b",
}


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def app_files(app, parts):
    files = []
    if "look" in parts:
        files += [f"{app}.xml", f"{app}_ALL_Images.zip"]
    if "worker" in parts:
        files.append(APPS[app]["worker"])
    return files


class HeadUnit:
    def __init__(self, host, fingerprint=None):
        self.host = host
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
            raw = getpass.getpass(f"root@{self.host} password (hidden, try {attempt + 1}/3): ")
            password = raw.replace("\x1b[200~", "").replace("\x1b[201~", "")
            password = "".join(c for c in password if c.isprintable()).strip()
            try:
                self.transport.auth_password("root", password)
                return
            except paramiko.AuthenticationException:
                print("  Wrong password. Check that the keyboard is set to English.")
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
        # On split NBT Evo units, SSH lands on one node and the HMI files live on hu-omap.
        out, _, code = self.run("on -f hu-omap /bin/sh -c 'test -d " + PLUGINS + " && echo ok'", timeout=30)
        if code == 0 and out.strip() == b"ok":
            return "on -f hu-omap "
        out, _, code = self.run("/bin/sh -c 'test -d " + PLUGINS + " && echo ok'", timeout=30)
        if code == 0 and out.strip() == b"ok":
            return ""
        raise SystemExit(f"Cannot find {PLUGINS} on the head unit. Are the ID6 apps installed?")

    def sh(self, script, stdin=b"", timeout=180, check=True):
        out, err, code = self.run(self.prefix + "/bin/sh -c " + shlex.quote(script), stdin, timeout)
        if check and code != 0:
            raise SystemExit(f"Command failed ({code}): {script}\n{err}")
        return out, code

    def read(self, path):
        out, code = self.sh(f"test -f {path} && cat {path}", check=False)
        return out if code == 0 else None


def classify(rel, data):
    if data is None:
        return "missing"
    digest = sha256(data)
    if digest == OFFICIAL[rel]:
        return "official v0.7.6"
    if digest == sha256((ROOT / "apps" / rel).read_bytes()):
        return "mod installed"
    return "other version"


def cmd_status(hu, args):
    for app in args.apps:
        print(f"\n{app}")
        for name in app_files(app, ("look", "worker")):
            rel = f"{app}/{name}"
            print(f"  {name:32} {classify(rel, hu.read(f'{PLUGINS}/{rel}'))}")
    out, _ = hu.sh(f"ls -d {BACKUPS}/{BACKUP_PREFIX}* 2>/dev/null; true")
    names = out.decode().split()
    print("\nBackups made by this installer:" if names else "\nNo backups made by this installer yet.")
    for n in names:
        print("  " + n)


def cmd_install(hu, args):
    plan = []
    for app in args.apps:
        if hu.sh(f"test -d {PLUGINS}/{app}", check=False)[1] != 0:
            print(f"{app}: not installed on the car. Install it with the official ID6 Apps installer first. Skipping.")
            continue
        todo = []
        for name in app_files(app, args.parts):
            rel = f"{app}/{name}"
            live = hu.read(f"{PLUGINS}/{rel}")
            state = classify(rel, live)
            if state == "mod installed":
                print(f"{rel}: already installed.")
            elif state == "official v0.7.6" or (args.force and live is not None):
                todo.append((name, live, state))
            else:
                print(f"{rel}: {state}. This mod only replaces the official v0.7.6 files. Skipping {app}.")
                todo = None
                break
        if todo:
            plan.append((app, todo))
    if not plan:
        print("\nNothing to install.")
        return
    print("\nWill replace:")
    for app, todo in plan:
        for name, _, state in todo:
            print(f"  {app}/{name}  ({state})")
    if args.dry_run:
        print("\nDry run: nothing was changed.")
        return

    backup = f"{BACKUPS}/{BACKUP_PREFIX}{time.strftime('%Y%m%d-%H%M%S')}"
    for app, todo in plan:
        live_dir = f"{PLUGINS}/{app}"
        hu.sh(f"mkdir -p {backup}/{app}")
        for name, live, _ in todo:
            hu.sh(f"cp -p {live_dir}/{name} {backup}/{app}/{name}")
            if hu.read(f"{backup}/{app}/{name}") != live:
                raise SystemExit(f"Backup check failed for {app}/{name}. Nothing in {app} was replaced.")
        for name, _, _ in todo:
            data = (ROOT / "apps" / app / name).read_bytes()
            mode = "755" if name == APPS[app]["worker"] else "644"
            hu.sh(f"umask 022; rm -f {live_dir}/{name}.new; cat > {live_dir}/{name}.new; chmod {mode} {live_dir}/{name}.new",
                  stdin=data)
            if hu.read(f"{live_dir}/{name}.new") != data:
                hu.sh(f"rm -f {live_dir}/*.new", check=False)
                raise SystemExit(f"Upload check failed for {app}/{name}. Nothing in {app} was replaced.")
            print(f"  staged {app}/{name}")
        hu.sh("; ".join(f"mv {live_dir}/{n}.new {live_dir}/{n}" for n, _, _ in todo))
        for name, _, _ in todo:
            ok = hu.read(f"{live_dir}/{name}") == (ROOT / "apps" / app / name).read_bytes()
            print(f"  {'OK  ' if ok else 'FAIL'} {app}/{name}")
            if not ok:
                raise SystemExit(f"Live file check failed. Run: python install.py restore --backup {backup}")
    print(f"\nDone. Originals saved on the head unit in {backup}")
    print("Restart iDrive while parked: hold the volume knob until the screen goes dark.")


def cmd_restore(hu, args):
    backup = args.backup
    if not backup:
        out, _ = hu.sh(f"ls -d {BACKUPS}/{BACKUP_PREFIX}* 2>/dev/null; true")
        names = sorted(out.decode().split())
        if not names:
            raise SystemExit("No backup made by this installer was found. Use --backup <folder on the head unit>.")
        backup = names[-1]
    print(f"Restoring from {backup}")
    restored = 0
    for app in args.apps:
        out, _ = hu.sh(f"ls {backup}/{app} 2>/dev/null; true")
        for name in out.decode().split():
            if name not in app_files(app, ("look", "worker")):
                continue
            data = hu.read(f"{backup}/{app}/{name}")
            live = f"{PLUGINS}/{app}/{name}"
            if args.dry_run:
                print(f"  would restore {app}/{name}")
                continue
            hu.sh(f"cp -p {backup}/{app}/{name} {live}.new && mv {live}.new {live}")
            ok = hu.read(live) == data
            print(f"  {'OK  ' if ok else 'FAIL'} {app}/{name}")
            restored += ok
    if not args.dry_run:
        print(f"\nRestored {restored} file(s). Restart iDrive while parked: hold the volume knob until the screen goes dark.")


def main():
    p = argparse.ArgumentParser(description="ID6 Deck Mods installer (HybridDeck, BoostDeck, WarmDeck).")
    p.add_argument("command", choices=["status", "install", "restore"])
    p.add_argument("--host", default=DEFAULT_HOST, help=f"head unit SSH address (default {DEFAULT_HOST})")
    p.add_argument("--apps", default=",".join(APPS), help="comma-separated list, e.g. HybridDeck,WarmDeck")
    p.add_argument("--look-only", action="store_true", help="install only the new look (XML + images)")
    p.add_argument("--workers-only", action="store_true", help="install only the patched workers (no ENET needed)")
    p.add_argument("--backup", help="restore: backup folder on the head unit (default: newest from this installer)")
    p.add_argument("--fingerprint", help="expected SSH host key, e.g. SHA256:abc... (skips the yes prompt)")
    p.add_argument("--force", action="store_true", help="replace files even if they are not the official v0.7.6 ones")
    p.add_argument("--dry-run", action="store_true", help="show what would change without changing anything")
    args = p.parse_args()
    args.apps = [a.strip() for a in args.apps.split(",") if a.strip()]
    unknown = [a for a in args.apps if a not in APPS]
    if unknown:
        p.error(f"unknown app(s): {', '.join(unknown)}")
    if args.look_only and args.workers_only:
        p.error("use only one of --look-only and --workers-only")
    args.parts = ("look",) if args.look_only else ("worker",) if args.workers_only else ("look", "worker")
    for rel in OFFICIAL:
        if not (ROOT / "apps" / rel).is_file():
            sys.exit(f"Missing {ROOT / 'apps' / rel}. Download the whole repository.")
    hu = HeadUnit(args.host, args.fingerprint)
    {"status": cmd_status, "install": cmd_install, "restore": cmd_restore}[args.command](hu, args)


if __name__ == "__main__":
    main()
