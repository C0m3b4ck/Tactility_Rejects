# Custom build scripts

Tactility's build normally enables every feature. This repository adds a small set of scripts that
let you choose which features each firmware is built with — so it fits a smaller flash — and that
keep the repository in sync with the official one even though it is not marked as a GitHub fork.
They live in this directory alongside the rest of the build tooling.

The scripts never remove code from the tree. They decide which features are **enabled** when a
device configuration is generated, and the linker strips everything that ends up unreferenced. That
keeps the repository close enough to upstream to sync trivially.

| Tool | Purpose |
|------|---------|
| `select-features.py` | Choose exactly which features a firmware is built with — an interactive TUI, or `--set`/`--unset` for scripting. Writes a size-profile properties file. |
| `sync-upstream.py` | Merge the official Tactility repository (plus this repo's own GitHub-side commits) into the current branch and update the submodules. |
| `size-profiles/*.properties` | Named feature sets: `classic`, `lite`, `nano`, plus any `custom` profile you generate. |

`device.py` in the repository root consumes these profiles when it generates the `sdkconfig` used
by the build. All scripts are Python 3 with no extra packages; `select-features.py`'s TUI also
needs the `curses` module, which Linux/macOS Python ships with.

## How a build chooses its features

The feature set for a build is resolved in this order, highest priority first:

1. `--size-profile <name-or-path>` passed to `device.py`.
2. The device's `sizeProfile` property in its `device.properties`.
3. The default profile, `classic`.

A size profile is a properties file of `CONFIG_TT_FEATURE_*` and `CONFIG_TT_LANGUAGE_SELECTION`
lines — the knobs Tactility exposes in `Tactility/Kconfig`. `device.py` writes the profile's lines
into `sdkconfig` **first**, then the device's own `sdkconfig.CONFIG_TT_FEATURE_<name>=y|n` lines
from `device.properties`, so a single device can pin a feature and override whatever the profile
says.

> The profile only switches features Tactility gates behind `CONFIG_TT_FEATURE_*` and
> `CONFIG_TT_LANGUAGE_SELECTION`. Hardware support — Wi-Fi, display, touch, audio codecs — comes
> from the device definition and is never touched by these scripts.

## Size profiles

| Profile | Mesh | Bluetooth | NFC | GPS | App Hub | Dev | Sound | Languages |
|---------|:----:|:---------:|:---:|:---:|:-------:|:---:|:-----:|:---------:|
| `classic` *(default)* | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |
| `lite` | — | ✅ | — | ✅ | ✅ | ✅ | ✅ | ✅ |
| `nano` | — | — | — | — | — | — | — | — |

- **`classic`** — every feature, exactly as the official repository ships it.
- **`lite`** — drops mesh and NFC for devices with limited flash; keeps Wi-Fi, Bluetooth, GPS,
  App Hub, development tools, sound and language packs.
- **`nano`** — the essentials only. Wi-Fi, the terminal, the shell and the QR-code app stay,
  because a device without them is hard to set up or recover; English only. No mesh, Bluetooth,
  NFC, GPS, App Hub, development tools or sound.

Select one when generating the device configuration:

```bash
python3 device.py <device> --size-profile nano    # or lite / classic
```

`--size-profile` also accepts the `--size-profile=<name>` form, and a path to any `.properties`
file — not just the ones in `Buildscripts/size-profiles/`.

## Choosing features one by one

`select-features.py` builds a custom profile on top of (or instead of) the built-in ones.

```bash
# Interactive TUI, starting from "classic" (the default base):
python3 Buildscripts/select-features.py

# Start from another profile and write somewhere specific:
python3 Buildscripts/select-features.py --base nano --out my-profile.properties

# Scripted, no terminal required (flags are repeatable):
python3 Buildscripts/select-features.py --base lite --unset CONFIG_TT_FEATURE_SOUND --out x.properties

# Print what a base resolves to, without changing anything:
python3 Buildscripts/select-features.py --list --base nano
```

| Flag | Meaning |
|------|---------|
| `--base <name-or-file>` | Profile or properties file to start from (default `classic`). |
| `--out <file>` | Where to write the selection (default `Buildscripts/size-profiles/custom.properties`). |
| `--set CONFIG` | Enable a feature without the TUI; repeatable. |
| `--unset CONFIG` | Disable a feature without the TUI; repeatable. |
| `--list` | Print the resolved feature states and exit. |

Using `--set`/`--unset` writes the profile and exits (no TUI). The TUI needs a terminal with
`curses` (Linux/macOS; Python on Windows has no `curses` module) — without one, use
`--set`/`--unset`/`--list`, which work everywhere.

TUI keys: **Up/Down** (or `k`/`j`) move, **Space** toggles the feature under the cursor, **a**
enables all, **n** disables all, **s** saves and exits, **q** quits without saving.

Build with the result:

```bash
python3 device.py <device> --size-profile custom            # the default output file
python3 device.py <device> --size-profile /path/to/profile.properties
```

### The switchable features

These are the only knobs a profile can turn; the list is kept in sync with `Tactility/Kconfig`.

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

### Pinning a feature per device

Individual features can also be pinned per device with `sdkconfig.CONFIG_TT_FEATURE_<name>=y|n`
lines in its `device.properties`; those win over the profile.

## Keeping up with upstream

This repository is intentionally **not** marked as a fork on GitHub, so there is no "Sync fork"
button and no branch-protection or pull-request workflow against the official repository.
`sync-upstream.py` is the replacement: it fetches `https://github.com/TactilityProject/Tactility`
and merges it into the current branch, then updates the submodules.

```bash
python3 Buildscripts/sync-upstream.py             # fetch + merge, then update submodules
python3 Buildscripts/sync-upstream.py --no-merge  # only fetch and report how far behind you are
python3 Buildscripts/sync-upstream.py --push      # ...and push the result to origin afterwards
```

| Flag | Meaning |
|------|---------|
| `--branch <name>` | The official branch to sync from (default `main`). |
| `--upstream-url <url>` | The official repository URL (default the TactilityProject one). |
| `--no-merge` | Only fetch and report how far behind the current branch is. |
| `--skip-origin` | Do not merge this repo's own `origin/<branch>` first. |
| `--push` | Push the result to `origin/<branch>` after a successful merge. |

The script merges, in order: **(1)** `origin/<branch>` — this repo's own remote branch, for commits
made directly on GitHub (e.g. README edits); skipped with `--skip-origin` — then **(2)**
`upstream/<branch>`, the official branch. Local commits are never rewritten and nothing is
force-pushed.

It refuses to run while there are uncommitted changes (use `--no-merge` to only fetch), adds or
repairs the `upstream` remote automatically, and updates submodules with
`git submodule update --init --recursive`.

If a merge conflicts, the conflicting files are listed and the merge is left in progress: resolve
them, `git add` the resolved files and `git commit` to finish, or `git merge --abort` to back out.
Rerun the script afterwards to confirm nothing else is missing.