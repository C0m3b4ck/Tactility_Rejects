#!/usr/bin/env python3
"""Interactive selector for the Tactility size profile features.

Pick exactly which features a firmware is built with, on top of (or instead of) the
nano/lite/classic profiles in Buildscripts/size-profiles/. The result is a properties file
that device.py consumes:

    python3 Buildscripts/select-features.py                     # start from "classic" in a TUI
    python3 Buildscripts/select-features.py --base nano         # start from the nano profile
    python3 Buildscripts/select-features.py --out my-profile.properties
    python3 Buildscripts/select-features.py --base lite --unset CONFIG_TT_FEATURE_SOUND --out x.properties
    python3 Buildscripts/select-features.py --list --base nano

Then build with:

    python3 device.py <device> --size-profile my-profile.properties
    # or, when the file lives in Buildscripts/size-profiles/:
    python3 device.py <device> --size-profile my-profile

The TUI needs a terminal with curses (Linux/macOS; Python on Windows has no curses module).
Without a terminal, use --set/--unset/--list, which work everywhere.

Keys in the TUI:
    Up/Down (or k/j)  move          Space        toggle the feature under the cursor
    a                 enable all    n            disable all
    s                 save and exit q            quit without saving

Note: the file only controls features that Tactility gates with CONFIG_TT_FEATURE_* and
CONFIG_TT_LANGUAGE_SELECTION (see Tactility/Kconfig). Hardware support (Wi-Fi, display,
touch, audio codecs) comes from the device definition and is never touched here.
"""

import argparse
import os
import sys

SCRIPT_DIRECTORY = os.path.dirname(os.path.abspath(__file__))
REPOSITORY_ROOT = os.path.dirname(SCRIPT_DIRECTORY)
SIZE_PROFILES_DIRECTORY = os.path.join(REPOSITORY_ROOT, "Buildscripts", "size-profiles")
DEFAULT_BASE = "classic"
DEFAULT_OUTPUT = os.path.join(SIZE_PROFILES_DIRECTORY, "custom.properties")

# The features a size profile can switch, in the order the TUI shows them. Each entry is
# (config symbol, label, what it controls). Keep in sync with Tactility/Kconfig.
FEATURES = [
    ("CONFIG_TT_FEATURE_MESH", "Mesh", "MeshCore and Meshtastic modules, MeshChat and Mesh settings apps. The mesh libraries are large: over 200 KiB of flash."),
    ("CONFIG_TT_FEATURE_BLUETOOTH", "Bluetooth", "Bluetooth module, Bluetooth manage/peer settings apps and the Bluetooth pairing service."),
    ("CONFIG_TT_FEATURE_NFC", "NFC", "NFC module."),
    ("CONFIG_TT_FEATURE_GPS", "GPS", "GPS modules, Add GPS and Location settings apps, GPS time service."),
    ("CONFIG_TT_FEATURE_APPHUB", "App Hub", "App Hub module and the App Hub, App Hub details and App details apps."),
    ("CONFIG_TT_FEATURE_DEVELOPMENT", "Development", "Development module, Development and Development prompt apps, remote access (telnet) server."),
    ("CONFIG_TT_FEATURE_SOUND", "Sound", "Sound module, audio decoder and Sound settings app. Devices without audio hardware are unaffected."),
    ("CONFIG_TT_LANGUAGE_SELECTION", "Language packs", "Translations, the Language settings app and the setup language page. Off means English only, saving about 90 KiB."),
]

FEATURE_CONFIG_NAMES = [feature[0] for feature in FEATURES]


def display_path(path):
    """The path as it should be shown to the user: relative to the repository when inside it"""
    relative = os.path.relpath(path, REPOSITORY_ROOT)
    return path if relative.startswith("..") else relative


def exit_with_error(message):
    print(f"select-features: {message}", file=sys.stderr)
    sys.exit(1)


def resolve_base(base_argument):
    """Resolves --base to the properties file whose CONFIG_* lines give the starting state"""
    if not base_argument:
        base_argument = DEFAULT_BASE
    named_path = os.path.join(SIZE_PROFILES_DIRECTORY, f"{base_argument}.properties")
    if os.path.isfile(named_path):
        return base_argument, named_path
    if os.path.isfile(base_argument):
        return os.path.basename(base_argument), base_argument
    available = sorted(
        name[:-len(".properties")] for name in os.listdir(SIZE_PROFILES_DIRECTORY)
        if name.endswith(".properties")
    ) if os.path.isdir(SIZE_PROFILES_DIRECTORY) else []
    exit_with_error(
        f"'{base_argument}' is not a size profile (no {named_path} and no such file). "
        f"Available profiles: {', '.join(available)}"
    )


def read_base_state(base_path):
    """Returns {config name: enabled} for the features present in the file; missing ones default to enabled"""
    state = {name: True for name in FEATURE_CONFIG_NAMES}
    with open(base_path, "r") as file:
        for line in file:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            key = key.strip()
            if key in state:
                state[key] = value.strip() == "y"
    return state


def write_selection(output_path, state, base_name):
    lines = [
        f"# Custom feature selection written by Buildscripts/select-features.py (base: {base_name}).",
        "# Build with: python3 device.py <device> --size-profile " + display_path(output_path),
        "# (or --size-profile <name> when this file lives in Buildscripts/size-profiles/)",
    ]
    lines.extend(f"{name}={'y' if enabled else 'n'}" for name, enabled in state.items())
    with open(output_path, "w") as file:
        file.write("\n".join(lines) + "\n")


def print_list(state, base_name):
    print(f"Features (base: {base_name}):")
    width = max(len(label) for _, label, _ in FEATURES)
    for name, label, _ in FEATURES:
        enabled = state[name]
        print(f"  [{'x' if enabled else ' '}] {label:<{width}}  ({name})")


def apply_scripted_changes(state, sets, unsets):
    for name in sets:
        if name not in state:
            exit_with_error(f"'{name}' is not a selectable feature (see --list)")
        state[name] = True
    for name in unsets:
        if name not in state:
            exit_with_error(f"'{name}' is not a selectable feature (see --list)")
        state[name] = False


def run_tui(state, base_name, output_path):
    try:
        import curses
    except ImportError:
        exit_with_error(
            "the curses module is not available (Windows?). Use --set/--unset instead, e.g.:\n"
            "  python3 Buildscripts/select-features.py --unset CONFIG_TT_FEATURE_MESH --out my.properties"
        )

    def draw(screen, cursor, stdscr):
        screen.erase()
        height, width = stdscr.getmaxyx()
        title = f" Tactility feature selector  (base: {base_name}) "
        screen.addstr(0, max(0, (width - len(title)) // 2), title, curses.A_BOLD)
        help_text = "Up/Down:move  Space:toggle  a:all  n:none  s:save  q:quit"
        screen.addstr(1, max(0, (width - len(help_text)) // 2), help_text, curses.A_DIM)
        row = 3
        for index, (name, label, description) in enumerate(FEATURES):
            if row + 2 >= height - 1:
                break
            marker = "[x]" if state[name] else "[ ]"
            prefix = ">" if index == cursor else " "
            label_text = f"{prefix} {marker} {label}"
            if index == cursor:
                screen.addstr(row, 1, label_text[:width - 2], curses.A_BOLD | curses.A_REVERSE)
            else:
                screen.addstr(row, 1, label_text[:width - 2], curses.A_BOLD)
            # Wrap the description onto the lines below the label
            description_row = row + 1
            column = 5
            for word in description.split():
                if column + len(word) + 1 >= width - 1:
                    description_row += 1
                    column = 5
                    if description_row + 1 >= height - 1:
                        break
                addition = word if column == 5 else " " + word
                screen.addstr(description_row, column, addition[:width - column - 1], curses.A_DIM)
                column += len(addition)
            row += 3
        screen.refresh()

    def main(stdscr):
        curses.curs_set(0)
        cursor = 0
        message = None
        while True:
            height, width = stdscr.getmaxyx()
            if height < 8 or width < 40:
                raise SystemExit("select-features: terminal too small (need at least 40x8)")
            draw(stdscr, cursor, stdscr)
            if message:
                stdscr.addstr(height - 1, 0, message[:width - 1], curses.A_DIM)
                stdscr.refresh()
            key = stdscr.getch()
            message = None
            if key in (ord("q"), ord("Q")):
                return
            if key in (ord("s"), ord("S")):
                write_selection(output_path, state, base_name)
                print(f"Wrote {output_path}")
                print("Build with: python3 device.py <device> --size-profile " + display_path(output_path))
                return
            if key in (ord("a"), ord("A")):
                for name in FEATURE_CONFIG_NAMES:
                    state[name] = True
                continue
            if key in (ord("n"), ord("N")):
                for name in FEATURE_CONFIG_NAMES:
                    state[name] = False
                continue
            if key in (curses.KEY_UP, ord("k")):
                cursor = (cursor - 1) % len(FEATURES)
            elif key in (curses.KEY_DOWN, ord("j")):
                cursor = (cursor + 1) % len(FEATURES)
            elif key in (curses.KEY_HOME, ord("g")):
                cursor = 0
            elif key in (curses.KEY_END, ord("G")):
                cursor = len(FEATURES) - 1
            elif key == ord(" "):
                name = FEATURES[cursor][0]
                state[name] = not state[name]

    try:
        curses.wrapper(main)
    except SystemExit as error:
        print(f"select-features: {error}", file=sys.stderr)
        sys.exit(1)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--base", default=None, help=f"The profile or properties file to start from (default: {DEFAULT_BASE})")
    parser.add_argument("--out", default=DEFAULT_OUTPUT, help=f"Where to write the selection (default: {display_path(DEFAULT_OUTPUT)})")
    parser.add_argument("--set", action="append", default=[], metavar="CONFIG", help="Enable a feature without the TUI (repeatable)")
    parser.add_argument("--unset", action="append", default=[], metavar="CONFIG", help="Disable a feature without the TUI (repeatable)")
    parser.add_argument("--list", action="store_true", help="Print the feature states and exit")
    arguments = parser.parse_args()

    base_name, base_path = resolve_base(arguments.base)
    state = read_base_state(base_path)
    apply_scripted_changes(state, arguments.set, arguments.unset)

    if arguments.list:
        print_list(state, base_name)
        return

    if arguments.set or arguments.unset:
        write_selection(arguments.out, state, base_name)
        print(f"Wrote {arguments.out}")
        return

    run_tui(state, base_name, arguments.out)


if __name__ == "__main__":
    main()