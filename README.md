# Le Guys

Le Guys is a standalone GTA VI race creator prototype with a VISE Luau runtime script, a Windows installer, and an external race editor. It is its own project; it is not an LMB component.

## First test release

The first test package is aimed at the current test setup: LMB 0.9.1 from Americas Launcher, using the same `larp.exe` that starts the game and a working VISE Luau installation beside that runner. The package includes the installer, race editor, and a short README. It does not include VISE or game files.

This is an early test. LarpCity and other VISE-compatible runners have not been verified in this release. The in-game route/checkpoint prototype is available, while traffic filtering depends on optional VISE modules and the editor's barricade/police settings are saved as race data; those scene assets are not implemented yet.

## Diagnostic logs

The installer and editor write timestamped, rotating logs under `%APPDATA%\LeGuys\logs`:

- `installer.log` records runner detection, VISE checks, install/update/uninstall actions, and failures.
- `editor.log` records race-library reads/writes, route imports, exports, and failures.
- The installer Settings tab and Race Editor each have an **Open diagnostic logs** button.
- The game script writes runtime messages through VISE to `vise.log`, including script load, route recording, race start/finish, and optional-feature availability.

When reporting a problem, include the exact steps that caused it and the relevant log files. Logs can include local file paths and route checkpoint coordinates; review them before sharing publicly.

## Install and test

1. Extract the complete test ZIP.
2. Run `LeGuys-Installer.exe` and select the `larp.exe` used by the test setup.
3. Check setup, install Le Guys, then start that same runner.
4. Confirm `leguys_race.luau` is active in VISE's Luau Scripts page.
5. Open the Race Editor from the installer, import the VISE route data, save a named race, and export it back to the same `scripts/.data/leguys_race.json` file.

Uninstall from the same installer by selecting the same runner and choosing **Uninstall Le Guys**. It removes recognized Le Guys files and leaves VISE and unrelated scripts alone.
