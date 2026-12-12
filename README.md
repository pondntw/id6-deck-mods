# ID6 Deck Mods

**English** | [ภาษาไทย](README.th.md)

Two mods for three [ID6 Apps](https://github.com/inotbarnacle/ID6_apps_prerelease) on BMW NBT Evo (iDrive 6) head units: **HybridDeck**, **BoostDeck** and **WarmDeck**.

1. **Readings without the ENET cable.** The official apps read the engine (DME) over the head unit's internal MOST diagnostic link when the ENET cable is unplugged, but the high-voltage battery (SME) and gearbox (EGS) readings only work over ENET. Small patches to the three data workers let them ask the SME and EGS over the same internal link. With the patches, HybridDeck works and BoostDeck and WarmDeck show transmission temperature while you drive, with no cable connected.
2. **A new "motorsport carbon" look.** The three gauge screens get a carbon background, red accents, cut-corner cards and slanted segment bars. Settings screens and menus are unchanged.

![The new look: WarmDeck, HybridDeck and BoostDeck](images/style-d-preview.png)

*Preview rendered on a computer with sample values. On the car, the value text uses the iDrive system font.*

## Contents

- [Compatibility](#compatibility)
- [What you need](#what-you-need)
- [Install](#install)
- [Check after installing](#check-after-installing)
- [Installer options](#installer-options)
- [Remove the mods / restore the originals](#remove-the-mods--restore-the-originals)
- [Troubleshooting](#troubleshooting)
- [What exactly is changed](#what-exactly-is-changed)
- [Building from source](#building-from-source)
- [Credits and license](#credits-and-license)

## Compatibility

| | |
| --- | --- |
| Tested car | BMW F30 330e (plug-in hybrid) |
| Head unit | NBT Evo, firmware NBTevo_Y22292I |
| Screen | 1280 × 480 (wide, 8:3) |
| ID6 Apps version | **v0.7.6** (installed with the official installer) |

- The installer only replaces files that are byte-for-byte the official v0.7.6 files. If your apps are another version, it skips them and changes nothing.
- The new look is drawn for the **1280 × 480** screen. Don't install it on narrower screens (the official installer uses compact layouts there). Use `--workers-only` to install only the no-cable patches.
- The no-cable patches work only if your car's internal MOST link reaches the SME and EGS. This was verified on the tested car. On other cars, the worst case is that those readings show a dash when the cable is unplugged, as they do today.
- HybridDeck is only useful on plug-in hybrids.

## What you need

1. **The official ID6 Apps v0.7.6** with HybridDeck, the Dashboard package (BoostDeck) and WarmDeck already installed using the [official installer](https://github.com/inotbarnacle/ID6_apps_prerelease/blob/main/Installer.md). These mods change those apps and don't install them.
2. **A wired ENET cable** (OBD-II to Ethernet) and a Windows or macOS computer with an Ethernet port or USB Ethernet adapter.
3. **Python 3.8 or newer.** Download it from [python.org](https://www.python.org/downloads/). On Windows, tick **"Add python.exe to PATH"** in the installer.
4. **Bavarian SSH Client** from [ssh.bavarian-aa.uk](https://ssh.bavarian-aa.uk/) to turn on temporary SSH on the head unit, the same as for the official installer.
5. **The head unit root password.** It is the default password that the official ID6 Apps installer uses. You type it yourself when the installer asks, and it is never saved.

## Install

### 1. Download this repository

Use **Code → Download ZIP** on GitHub and unzip it, or:

```
git clone https://github.com/pondntw/id6-deck-mods.git
cd id6-deck-mods
```

### 2. Install the Python package

Open a terminal (Windows: **PowerShell**; macOS: **Terminal**) in the `id6-deck-mods` folder:

Windows:

```
py -m pip install -r requirements.txt
```

macOS:

```
python3 -m pip install -r requirements.txt
```

On macOS, type `python3` wherever this guide says `python`.

### 3. Connect to the car

1. Park, apply the parking brake, and switch the ignition on so iDrive is awake. Keep the car awake for the whole process. A battery charger is a good idea.
2. Plug the ENET cable into the OBD-II port and into the computer.
3. Wait about a minute until the computer gets an automatic `169.254.x.x` address on that Ethernet adapter.

### 4. Enable temporary SSH

Open Bavarian SSH Client and choose **Enable SSH**. Leave the IP field empty for automatic discovery. Wait until it says SSH is enabled. Temporary SSH lasts until iDrive restarts.

### 5. Check what is on the car (read-only)

```
python install.py status
```

1. The installer shows the head unit's SSH host key and asks you to confirm. Type `yes`.
2. Type the root password. Nothing appears while you type, which is normal.
3. Every file should show `official v0.7.6`. Any file marked `missing` or `other version` will be skipped during install.

### 6. Install

```
python install.py install
```

The installer:

1. shows which files it will replace,
2. copies the current files into `/var/opt/hmi/data/ID5/PluginBackups/id6-deck-mods-<date-time>/` on the head unit and checks the copies,
3. uploads each new file as a temporary `.new` file, reads it back and compares every byte,
4. swaps the files into place only after all checks for that app pass, then checks the live files again.

If a check fails, that app is left unchanged and the installer stops. Note the backup folder it prints at the end.

To see what would happen without changing anything, add `--dry-run`.

### 7. Restart iDrive

While parked, **hold the volume knob until the screen goes dark**. iDrive restarts in about a minute. Temporary SSH turns off at this point, which is expected.

## Check after installing

1. Open **My Vehicle → HybridDeck / BoostDeck / WarmDeck**. Each should show the new look with live values.
2. Unplug the ENET cable and open the apps again, ideally with the engine running. HybridDeck values and the BoostDeck/WarmDeck transmission temperature should still update. Without the cable, updates are a bit slower.
3. BoostDeck settings (units, bars/dials, gauge choice, alerts) are kept, because the mod doesn't touch the settings file.

## Installer options

| Option | What it does |
| --- | --- |
| `status` | Read-only. Shows the state of every file and lists backups. |
| `install` | Backs up, uploads, verifies and swaps in the mods. |
| `restore` | Puts back the newest backup made by this installer. |
| `--apps HybridDeck,WarmDeck` | Only these apps (default: all three). |
| `--look-only` | Only the new look (XML layout and images). |
| `--workers-only` | Only the no-cable patches (the data workers). Use this on narrower screens. |
| `--dry-run` | Shows what would change and changes nothing. |
| `--host 169.254.x.x` | Head unit SSH address if it isn't the usual `169.254.199.99`. |
| `--backup <folder>` | With `restore`: restore from this backup folder on the head unit. |
| `--fingerprint SHA256:...` | Checks the host key automatically instead of asking. |
| `--force` | Replaces files even if they are not the official v0.7.6 files. Not recommended. |

Examples:

```
python install.py install --apps WarmDeck
python install.py install --workers-only
python install.py install --dry-run
```

## Remove the mods / restore the originals

Enable temporary SSH again (steps 3–4), then:

```
python install.py restore
```

This restores the newest backup made by this installer, checking every file. To use an older backup, run `python install.py status` to list them, then:

```
python install.py restore --backup /var/opt/hmi/data/ID5/PluginBackups/id6-deck-mods-20261213-120000
```

Restart iDrive (hold the volume knob) afterwards.

You can also reinstall the apps with the official ID6 Apps installer, which overwrites these mods.

## Troubleshooting

| Problem | What to do |
| --- | --- |
| `paramiko is missing` | Run step 2 again. |
| Connection timed out / refused | Make sure Bavarian SSH Client says SSH is enabled and iDrive hasn't restarted since. Check that the computer has a `169.254.x.x` address on the ENET adapter. Try `--host` with the address Bavarian SSH Client shows. |
| `Wrong password` | Make sure the keyboard is set to English. Nothing appears on screen while you type or paste. |
| `Cannot find /var/opt/hmi/data/ID5/Plugins` | The ID6 Apps aren't installed. Install them with the official installer first. |
| A file shows `other version` | Your apps aren't the official v0.7.6 build. Update with the official installer to v0.7.6, then run this installer. |
| The app shows a blank screen or the old look | Restart iDrive again. If it persists, run `python install.py restore`. |
| Values show `--` without the cable | Your car's MOST link may not reach the SME/EGS. Plug the cable in to use those readings. |
| You updated the ID6 Apps | The official installer overwrites these mods. Run `python install.py install` again; it only proceeds if the new files are v0.7.6. |

## What exactly is changed

Only these files inside `/var/opt/hmi/data/ID5/Plugins/` are replaced. Nothing else on the head unit, in the car's control units, or in the iDrive system files is changed.

| App | Files |
| --- | --- |
| HybridDeck | `HybridDeck.xml`, `HybridDeck_ALL_Images.zip`, `hybriddeck-collector-qnx` |
| BoostDeck | `BoostDeck.xml`, `BoostDeck_ALL_Images.zip`, `boostdeck-collector-qnx` |
| WarmDeck | `WarmDeck.xml`, `WarmDeck_ALL_Images.zip`, `warmdeck-collector-qnx` |

- **Look (XML + images):** only the main gauge screen's layout and pictures. Every value the apps update keeps its ID, so the app programs (`lib*.so`) are unchanged. BoostDeck settings and alert screens are unchanged.
- **Workers:** 13–18 bytes each. The read-only diagnostic requests are unchanged; only which control unit may use the internal MOST link changes. See [docs/PATCHES.md](docs/PATCHES.md) for every byte.
- SHA-256 checksums of all files: [SHA256SUMS](SHA256SUMS).

> **Disclaimer.** Use at your own risk, only while parked, and keep the originals backed up. This project is not affiliated with or endorsed by BMW AG. BMW, iDrive and NBT Evo are trademarks of BMW AG and are used here only to describe compatibility.

## Building from source

Everything in `apps/` can be rebuilt from the official v0.7.6 packages (`hybriddeck.zip`, `dashboard.zip`, `warmdeck.zip` in the ID6 Apps repository).

```
python -m pip install pillow
```

1. Unzip the three packages into one folder so that it contains `hybriddeck/HybridDeck`, `dashboard/BoostDeck` and `warmdeck/WarmDeck`.
2. Rebuild the look. This needs the Arial Bold Italic font from Windows.

   ```
   python tools/make_style_d.py <unzipped folder> build
   ```

3. Rebuild the patched workers. The script checks the inputs are the official files and the outputs match `apps/`.

   ```
   python tools/patch_workers.py <unzipped folder>/hybriddeck/HybridDeck/hybriddeck-collector-qnx <unzipped folder>/dashboard/BoostDeck/boostdeck-collector-qnx <unzipped folder>/warmdeck/WarmDeck/warmdeck-collector-qnx -o build
   ```

4. Optional: render a computer preview of a built app with sample values.

   ```
   python tools/preview.py build/WarmDeck WarmDeck warm.png "50=48.0 °C" "51=71.0 °C" "52=22.0 °C"
   ```

## Credits and license

- [ID6 Apps](https://github.com/inotbarnacle/ID6_apps_prerelease) by the ID6 Apps contributors (MIT). HybridDeck, BoostDeck and WarmDeck, their programs and data workers come from that project.
- **Ivan Hryhoriev** contributed the original WarmDeck prototype and warm-up dashboard design.
- The look, installer and worker patches in this repository are released under the [MIT License](LICENSE).
