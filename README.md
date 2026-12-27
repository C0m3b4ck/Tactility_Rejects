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

Feel free to open an issue with a device that you want to have supported!

**Official Tactility links:**

- [Main website](https://tactilityproject.org)
- [Installer](https://install.tactilityproject.org)
- [Documentation](https://docs.tactilityproject.org)

## License

[GNU General Public License Version 3](LICENSE.md)
