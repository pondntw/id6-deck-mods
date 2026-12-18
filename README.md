# ID6 Deck Mods

**English** | [ภาษาไทย](README.th.md)

A complete, ready-to-install pack of four apps for BMW NBT Evo (iDrive 6) head units, with a new **"motorsport carbon"** look:

| App | Shows |
| --- | --- |
| **SportDeck** | Live engine power and torque, RPM, oil temperature, boost, oil pressure, coolant, and a G-force plot |
| **BoostDeck** | Nine configurable gauges (boost, temperatures, timing, voltage, RPM, throttle and more) |
| **WarmDeck** | Engine oil, coolant and transmission warm-up with targets, an estimated warm-up time and an RPM guide |
| **HybridDeck** | Plug-in hybrid battery charge, power, health, voltage, current and temperatures |

The apps come from the open-source [iDriveDeck](https://github.com/inotbarnacle/iDriveDeck) project (formerly ID6 Apps): SportDeck, WarmDeck and HybridDeck from version **v0.7.20**, and BoostDeck from **v0.7.6**, the last version with its own **Gauge color** menu. This pack keeps their programs as released, except small worker patches that make every app update faster and fix two readings (see [What exactly is changed](#what-exactly-is-changed)), and replaces only the main gauge screen of each app: carbon background, red accents, cut-corner cards and slanted segment bars. Settings screens and menus are unchanged.

You don't need to install anything from the original project first. The installer here checks the head unit and installs all four apps.

![The new look: SportDeck, BoostDeck, WarmDeck and HybridDeck](images/style-d-preview.png)

*Preview rendered on a computer with sample values. On the car, the value text uses the iDrive system font.*

## Contents

- [Compatibility](#compatibility)
- [What you need](#what-you-need)
- [Install](#install)
- [Check after installing](#check-after-installing)
- [Using the apps](#using-the-apps)
- [Installer options](#installer-options)
- [Uninstall / restore the previous version](#uninstall--restore-the-previous-version)
- [Troubleshooting](#troubleshooting)
- [What exactly is changed](#what-exactly-is-changed)
- [Building from source](#building-from-source)
- [Credits and license](#credits-and-license)

## Compatibility

- **Head unit:** NBT Evo running QNX 6.5 whose iDrive framework files match one of the pairs approved by iDriveDeck v0.7.20 ([compat/framework-profiles.json](compat/framework-profiles.json), from the iDriveDeck [compatibility matrix](https://github.com/inotbarnacle/iDriveDeck/blob/main/source/docs/COMPATIBILITY.md)). The installer checks this automatically and stops if your unit isn't listed.
- **Display:** wide 8:3 screens: 1280 × 480, 1440 × 540 or 1920 × 720. The new look isn't made for the narrower 800 × 480 or 960 × 480 screens; the installer stops on those.
- **Developed on:** BMW F30 330e, NBTevo_Y22292I, 1280 × 480.
- **Readings depend on the car.** Values your car's control units don't report show `--`. HybridDeck is only useful on plug-in hybrids.

## What you need

1. **A wired ENET cable** (OBD-II to Ethernet) and a Windows or macOS computer with an Ethernet port or a USB Ethernet adapter.
2. **Python 3.8 or newer** from [python.org](https://www.python.org/downloads/). On Windows, tick **"Add python.exe to PATH"** in the Python installer.
3. **Bavarian SSH Client** from [ssh.bavarian-aa.uk](https://ssh.bavarian-aa.uk/) to turn on temporary SSH on the head unit.
4. **The head unit root password.** It is the default password used by the official iDriveDeck installer. You type it yourself when asked; it is never saved.
5. Optional but recommended: a battery charger connected to the car.

## Install

### 1. Download this repository

On GitHub, choose **Code → Download ZIP** and unzip it, or run:

```
git clone https://github.com/pondntw/id6-deck-mods.git
cd id6-deck-mods
```

### 2. Install the Python package

Open a terminal in the `id6-deck-mods` folder (Windows: **PowerShell**; macOS: **Terminal**).

Windows:

```
py -m pip install -r requirements.txt
```

macOS:

```
python3 -m pip install -r requirements.txt
```

On macOS, type `python3` wherever this guide says `python`. On Windows, `py` also works in place of `python`.

### 3. Connect to the car

1. Park, apply the parking brake and switch the ignition on so iDrive is awake. Keep it awake for the whole process.
2. Plug the ENET cable into the OBD-II port and into the computer.
3. Wait about a minute until the computer gets an automatic `169.254.x.x` address on that Ethernet adapter.

### 4. Enable temporary SSH

Open Bavarian SSH Client and choose **Enable SSH**. Leave the IP field empty for automatic discovery. Wait until it reports that SSH is enabled. Temporary SSH lasts until iDrive restarts.

### 5. Check the car (read-only)

```
python install.py status
```

1. The installer shows the head unit's SSH host key and asks you to confirm. Type `yes`.
2. Type the root password. Nothing appears while you type; that's normal.
3. It runs four checks and shows which apps are installed:

```
Compatibility checks
  OK   QNX 6.5 ARM head unit: ...
  OK   iDrive framework: matches the approved NBTevo_... pair
  OK   Display: 1280x480
  OK   Connector IDs: free
```

All four checks must say `OK` before you install. This command changes nothing.

### 6. Install

```
python install.py install
```

The installer:

1. runs the same checks and stops without changing anything if one fails,
2. uploads each app to a staging folder on the head unit, reads every file back and compares it byte for byte,
3. keeps extra files from an existing app folder, such as `gateway-ip.txt`,
4. moves any existing app folder to `/var/opt/hmi/data/ID5/PluginBackups/id6-deck-mods-<date-time>/`,
5. moves the new app folder into place and checks the installed files again.

Note the backup folder it prints at the end. Add `--dry-run` to see what would happen without changing anything.

### 7. Restart iDrive

While parked, **hold the volume knob until the screen goes dark**. iDrive restarts in about a minute. Temporary SSH turns off at this point, which is expected.

## Check after installing

1. Open **My Vehicle**. SportDeck, BoostDeck, WarmDeck and HybridDeck should be listed.
2. Open each app. It should show the new look and live values after a few seconds. Start the engine to see engine readings.
3. Unplug the ENET cable and open the apps again. iDriveDeck v0.7.20 reads the car over the head unit's internal MOST link when the cable is unplugged, so most values keep updating, a little more slowly.

## Using the apps

- **SportDeck**
  - Power and torque are live values. SportDeck reads the actual crankshaft torque from the engine control unit several times a second (the same quantity the car's own Sport Display uses), and power is calculated from torque and RPM. They are the combustion engine's figures; on a hybrid the electric motor's contribution isn't included.
  - **OPTIONS**: choose the full scale of the power and torque bars, metric or imperial units, and reset the peak G.
  - G-force comes from the stability control unit (DSC) or, if it doesn't answer, from the engine control unit. Whether a source is available depends on the car. If neither answers, the plot shows "Waiting for DSC".
- **BoostDeck:** **OPTIONS → BoostDeck settings** chooses the gauges, units, bars or circular dials, alerts and the **Gauge color** (8 colours or Multicolor). The carbon look draws the bars in every Gauge color.
- **WarmDeck:** each arc turns from blue to orange to green when the fluid reaches its target (oil 85 °C, coolant 75 °C, transmission 40 °C).
- **HybridDeck:** if readings pause, choose **OPTIONS → Refresh** to start them again.

## Installer options

| Option | What it does |
| --- | --- |
| `status` | Read-only. Runs the checks and shows what is installed and which backups exist. |
| `install` | Checks, stages, verifies and installs the apps. Skips apps that are already this version. |
| `restore` | Undoes the newest install made by this installer (see below). |
| `--apps SportDeck,WarmDeck` | Only these apps (default: all four). |
| `--dry-run` | Shows what would change and changes nothing. |
| `--reinstall` | Installs again even if the same version is already installed. |
| `--display 1280x480` | Display size, if the installer can't detect it. |
| `--gateway 169.254.x.x` | Writes this diagnostic gateway address to each app's `gateway-ip.txt`. Normally not needed: the apps find the gateway themselves. |
| `--host 169.254.x.x` | Head unit SSH address if it isn't the usual `169.254.199.99`. |
| `--backup <folder>` | With `restore`: use this backup folder on the head unit. |
| `--fingerprint SHA256:...` | Checks the host key automatically instead of asking. |
| `--show-password` | Shows the password while you type, for terminals where hidden typing drops characters. |
| `--force` | Installs even if a check fails. Not recommended. |

Examples:

```
python install.py install --apps SportDeck
python install.py install --dry-run
python install.py restore --apps BoostDeck
```

## Uninstall / restore the previous version

Enable temporary SSH again (steps 3–4), then:

```
python install.py restore
```

For each app in the newest backup:

- If the app was installed before, the previous version is put back.
- If it wasn't installed before, it is removed.

The version being taken out is kept in `PluginBackups/id6-deck-mods-removed-<date-time>/`, so nothing is deleted. To use an older backup, list them with `python install.py status`, then:

```
python install.py restore --backup /var/opt/hmi/data/ID5/PluginBackups/id6-deck-mods-20261213-120000
```

Restart iDrive (hold the volume knob) afterwards.

## Troubleshooting

| Problem | What to do |
| --- | --- |
| `paramiko is missing` | Run step 2 again. |
| Connection timed out or refused | Check that Bavarian SSH Client says SSH is enabled and that iDrive hasn't restarted since. Check that the computer has a `169.254.x.x` address on the ENET adapter. Try `--host` with the address Bavarian SSH Client shows. |
| `Wrong password` | Make sure the keyboard is set to English. Nothing appears on screen while you type or paste. If the installer reports fewer characters than your password has, add `--show-password` to type it visibly. |
| `iDrive framework: FAIL` | Your firmware isn't on the approved list, so these app programs may not work on it. Check the iDriveDeck project for support for your firmware. |
| `Display: FAIL` | Your screen isn't a supported wide screen, or it couldn't be detected. If you know it's 1280 × 480, add `--display 1280x480`. |
| `Connector IDs: FAIL` | Another app already uses the same ID. Remove that app first, or install only the other apps with `--apps`. |
| An app doesn't appear in My Vehicle | Restart iDrive again. If it still doesn't appear, run `python install.py status` and `restore` if needed. |
| A value shows `--` | That reading isn't available on your car or right now (for example, engine values with the engine off). |
| You ran the official iDriveDeck installer afterwards | It replaces these apps with the official look. Run `python install.py install` again. |

## What exactly is changed

The installer only touches these four folders in `/var/opt/hmi/data/ID5/Plugins/`, plus its own staging and backup folders in `/var/opt/hmi/data/ID5/`. Nothing in the car's control units or in the iDrive system files is changed.

| App | Files | Changed from the official release? |
| --- | --- | --- |
| SportDeck, WarmDeck, HybridDeck | `<App>.manifest`, `lib<App>.so` | No, official v0.7.20 files |
| BoostDeck | `BoostDeck.manifest`, `libBoostDeck.so` | No, official v0.7.6 files |
| WarmDeck, HybridDeck | `*-collector-qnx` | Yes: shorter pauses between readings (WarmDeck 1 s → 250 ms, HybridDeck 300 ms → 40 ms). WarmDeck also reads only over the head unit's internal MOST link, like SportDeck, because the official worker left this car's gateway refusing connections. See [docs/PATCHES.md](docs/PATCHES.md). |
| BoostDeck | `boostdeck-collector-qnx` | Yes: live OBD values (RPM, speed, load, MAP, MAF, throttle, pedal) every 160 ms instead of 2 s, as v0.7.20 does. Also, v0.7.6 only lets the engine computer use the head unit's internal MOST link, so without the ENET cable the transmission temperature was missing. The patch lets the gearbox use it too. See [docs/PATCHES.md](docs/PATCHES.md) and [tools/patch_workers.py](tools/patch_workers.py). |
| SportDeck | `sportdeck-collector-qnx` | Yes, a small change: torque comes from BMW data identifier 0x58BA (crankshaft torque) instead of OBD PIDs 0x62/0x63, which some engine computers such as the 330e's don't support. Torque, boost and oil pressure are read in one request, and G-force every 0.6 s, so values update several times faster without the ENET cable. See [tools/patch_sportdeck.py](tools/patch_sportdeck.py). |
| each app | `<App>.xml`, `<App>_ALL_Images.zip` | Yes: the main gauge screen's layout and pictures |

- Every value the apps update keeps its ID, so the app programs work with the new layout unchanged.
- The top accent line is red when no accent colour has been chosen.
- SHA-256 checksums of all files are in [SHA256SUMS](SHA256SUMS).

> **Disclaimer.** Use at your own risk, only while parked, and keep the backups. This project is not affiliated with or endorsed by BMW AG. BMW, iDrive and NBT Evo are trademarks of BMW AG and are used here only to describe compatibility.

## Building from source

The layouts and pictures in `apps/` can be rebuilt from the official packages: `hybriddeck.zip`, `warmdeck.zip` and `sportdeck.zip` from iDriveDeck v0.7.20, and `dashboard.zip` from ID6 Apps v0.7.6 for BoostDeck. BoostDeck v0.7.6 has no iDrive menu preview picture, so the third argument copies the one from the v0.7.20 `dashboard.zip`.

```
python -m pip install pillow
```

1. Unzip the three v0.7.20 packages into one folder so that it contains `hybriddeck/HybridDeck`, `warmdeck/WarmDeck` and `sportdeck/SportDeck`, and the v0.7.6 `dashboard.zip` into another folder so that it contains `dashboard/BoostDeck`.
2. Build. This needs the Arial Bold Italic font that comes with Windows. Use `build/SportDeck`, `build/WarmDeck` and `build/HybridDeck` from the first command, and `build076/BoostDeck` from the second.

   ```
   python tools/make_style_d.py <v0.7.20 folder> build
   python tools/make_style_d_v076.py <v0.7.6 folder> build076 <v0.7.20 dashboard>/BoostDeck/BoostDeck_ALL_Images.zip
   ```

3. Optional: render a computer preview of a built app with sample values.

   ```
   python tools/preview.py build/SportDeck SportDeck sport.png "50=184 hp" "51=310 Nm" "54=4980 RPM"
   ```

## Credits and license

- [iDriveDeck](https://github.com/inotbarnacle/iDriveDeck) (formerly ID6 Apps) by the iDriveDeck contributors, MIT License. SportDeck, BoostDeck, WarmDeck and HybridDeck, their programs, data workers and the approved firmware list come from that project.
- **Ivan Hryhoriev** contributed the original WarmDeck prototype and warm-up dashboard design.
- The new look, the installer and the tools in this repository are released under the [MIT License](LICENSE).
