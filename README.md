## Overview

Tactility is an operating system that focuses on the ESP32 microcontroller family.
It can load apps from SD card that were built with native C/C++ SDKs.

Due to the rapid evolution of the OS, some older or weaker devices, such as the Elecrow Crowpanel Basic 70, have been dropped from support, in order to not lag the OS behind.
This repo's aim is to restore support to these devices while keeping up with the newest additions to the OS.

## List of additionally supported devices

| Device | Made by | Tested | Dropped by official repo |
|--------|---------|:------:|--------------------------|
| Elecrow Crowpanel Basic 7.0 | Elecrow | ✅ | Never merged — [PR #878](https://github.com/TactilityProject/Tactility/pull/878) rejected (4 MB flash too tight) |
| ESP32-C6 | Espressif | ⬜ | [PR #793](https://github.com/TactilityProject/Tactility/pull/793), merged Dec 1, 2026 |
| LilyGO T-Display | LilyGO | ⬜ | [PR #793](https://github.com/TactilityProject/Tactility/pull/793), merged Dec 1, 2026 |
| M5Stack Cardputer | M5Stack | ⬜ | [PR #772](https://github.com/TactilityProject/Tactility/pull/772), v0.8.0 (Dec 12, 2026) |   

Note: the LilyGO T-Display needs the 16 MB flash variant. Tactility keeps user data in a flash "data" partition, and there is no 4 MB storage partition layout.

Feel free to open an issue with a device that you want to have supported!

## Size profiles

Firmware size can be tuned at build time with size profiles. A profile selects which features
are built in; no code is removed from this repository, and unreferenced code is stripped by the
linker:

| Profile | What's in it |
|---------|--------------|
| `classic` (default) | Every feature, as the official repository ships it |
| `lite` | No mesh or NFC; Wi-Fi, Bluetooth, GPS, App Hub, development tools, sound and language packs stay |
| `nano` | Only the essentials: Wi-Fi, terminal, shell and QR code. No mesh, Bluetooth, NFC, GPS, App Hub, development tools, sound or language packs (English only) |

Select one when generating the device configuration:

```bash
python3 device.py <device> --size-profile nano   # or lite / classic
```

To pick features one by one instead, use the interactive selector (or `--list`, `--set` and
`--unset` for scripting):

```bash
python3 Buildscripts/select-features.py
python3 device.py <device> --size-profile Buildscripts/size-profiles/custom.properties
```

The features a profile can switch are:

| Config symbol | Label | What it controls |
|---------------|-------|------------------|
| `CONFIG_TT_FEATURE_MESH` | Mesh | MeshCore and Meshtastic modules, MeshChat and Mesh settings apps. The mesh libraries are large: over 200 KiB of flash. |
| `CONFIG_TT_FEATURE_BLUETOOTH` | Bluetooth | Bluetooth module, the manage/peer settings apps and the Bluetooth pairing service. |
| `CONFIG_TT_FEATURE_NFC` | NFC | NFC module. |
| `CONFIG_TT_FEATURE_GPS` | GPS | GPS modules, the Add GPS and Location settings apps, the GPS time service. |
| `CONFIG_TT_FEATURE_APPHUB` | App Hub | App Hub module and the App Hub, App Hub details and App details apps. |
| `CONFIG_TT_FEATURE_DEVELOPMENT` | Development | Development module and apps, and the remote-access (telnet) server. |
| `CONFIG_TT_FEATURE_SOUND` | Sound | Sound module, audio decoder and Sound settings app. Devices without audio hardware are unaffected. |
| `CONFIG_TT_LANGUAGE_SELECTION` | Language packs | Translations, the Language settings app and the setup language page. Off means English only, saving about 90 KiB. |

Individual features can also be pinned per device with `sdkconfig.CONFIG_TT_FEATURE_<name>=y|n`
lines in its `device.properties`; those win over the profile.

For the full reference of these scripts — every flag, the switchable-feature table and the
upstream-sync workflow — see [Buildscripts/custom-build-scripts.md](Buildscripts/custom-build-scripts.md).

## Keeping up with upstream

This repository is not marked as a fork on GitHub, so there is no "Sync fork" button. To pull in
the official repository's commits (and the fork's own GitHub-side commits) and update the
submodules:

```bash
python3 Buildscripts/sync-upstream.py        # fetch and merge; report what is missing with --no-merge
python3 Buildscripts/sync-upstream.py --push # ...and push the result to origin
```

**Official Tactility links:**

- [Main website](https://tactilityproject.org)
- [Installer](https://install.tactilityproject.org)
- [Documentation](https://docs.tactilityproject.org)

## License

[GNU General Public License Version 3](LICENSE.md)
