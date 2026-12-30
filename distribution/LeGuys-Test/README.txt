LE GUYS — FIRST TEST RELEASE (build37)
Release ID: build37.

This is an early test package for the Le Guys race creator prototype. Le Guys is a standalone project; it is not an LMB component. This package is currently aimed at testing with LMB 0.9.1 from Americas Launcher. LarpCity and other runners have not been verified in this test release.

PACKAGE CONTENTS
- LeGuys-Installer.exe: install, update, uninstall, setup check, and log access
- LeGuys-Race-Editor.exe: name, edit, save, and export captured routes
- This README

INSTALL
1. Extract the whole ZIP to a folder.
2. Run LeGuys-Installer.exe.
3. Choose the same larp.exe you use to launch the game.
4. Click Check setup. VISE Luau must be installed beside that runner.
5. Click Install / Update Le Guys, then launch the same runner.
6. In VISE, open Luau Scripts and confirm leguys_race.luau is active.

ROUTE EDITOR
The in-game script records route points. Open the Race Editor from the installer, import the VISE file at scripts/.data/leguys_race.json, save a named race, and export the race back to that same file. Close the game before exporting, then reload the script in VISE or relaunch the runner.

DIAGNOSTICS
Installer and editor logs are stored in %APPDATA%\LeGuys\logs:
- installer.log
- editor.log

Both apps have an Open diagnostic logs button. The game script logs runtime events through VISE to vise.log in the VISE/runner folder. If something fails, record what you clicked and include the relevant logs. Logs may contain local paths and race checkpoint coordinates, so review them before sharing.

UNINSTALL
Run LeGuys-Installer.exe, select the same larp.exe, and click Uninstall Le Guys. Recognized leftover Le Guys scripts can be removed even if an old installer record is missing. VISE and unrelated scripts are left alone.

TEST LIMITS
This is a first test of install, script loading, route recording, route editing, export, and uninstall. Traffic changes are limited to optional spawn hooks. The editor can save barricade and police staging choices, but those props and scene assets are not implemented yet. VISE and game files are not included.
