"""Le Guys one-click Windows installer.

Select the runner executable (larp.exe). The installer checks the runner folder,
checks for the VISE Luau loader, previews the exact destination, then installs
only Le Guys' script. Existing Le Guys installs can be safely updated or removed.
"""
from __future__ import annotations

import hashlib
import json
import logging
import os
import shutil
import subprocess
import sys
import tempfile
import webbrowser
from datetime import datetime, timezone
from logging.handlers import RotatingFileHandler
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

APPDATA = Path(os.environ.get("APPDATA", Path.home()))
STATE_DIR = APPDATA / "LeGuys"
MANIFEST_DIR = STATE_DIR / "installs"
MOD_RELATIVE = Path("scripts") / "leguys_race.luau"
MOD_NAME = "leguys_race.luau"
SUPPORTED_BUILD = "1.0.2.1"
VISE_RELEASES_URL = "https://github.com/letilav0/VISE/releases/latest"
LOG_DIR = STATE_DIR / "logs"


def configure_logging() -> logging.Logger:
    logger = logging.getLogger("leguys.installer")
    logger.setLevel(logging.INFO)
    if logger.handlers:
        return logger
    log_path = LOG_DIR / "installer.log"
    try:
        LOG_DIR.mkdir(parents=True, exist_ok=True)
        handler = RotatingFileHandler(log_path, maxBytes=2_000_000, backupCount=4, encoding="utf-8")
    except OSError:
        fallback_dir = Path(tempfile.gettempdir()) / "LeGuys" / "logs"
        fallback_dir.mkdir(parents=True, exist_ok=True)
        log_path = fallback_dir / "installer.log"
        handler = RotatingFileHandler(log_path, maxBytes=2_000_000, backupCount=4, encoding="utf-8")
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
    logger.addHandler(handler)
    logger.info("Installer started; log file: %s", log_path)
    return logger


LOGGER = configure_logging()


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def is_leguys_script(path: Path) -> bool:
    """Recognize an older Le Guys copy so uninstall does not reactivate it."""
    try:
        text = path.read_text(encoding="utf-8", errors="ignore").casefold()
    except OSError:
        return False
    return "leguys.route.v1." in text and "leguys.race.v1." in text


def payload_path() -> Path:
    # PyInstaller puts bundled data in _MEIPASS; source runs from the repository.
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parents[1]))
    return base / "payload" / MOD_NAME


def manifest_path(runner: Path) -> Path:
    key = hashlib.sha256(str(runner.resolve()).casefold().encode("utf-8")).hexdigest()[:16]
    return MANIFEST_DIR / f"{key}.json"


def find_vise(runner_dir: Path) -> tuple[bool, str]:
    # VISE Runner Bundle places scripts and plugins beside the selected runner.
    plugin_candidates = [
        runner_dir / "plugins" / "vise-luau.asi",
        runner_dir / "plugins" / "vise-luau.dll",
    ]
    ini = runner_dir / "vise.ini"
    scripts = runner_dir / "scripts"
    has_loader = any(p.is_file() for p in plugin_candidates)
    if has_loader and ini.is_file() and scripts.is_dir():
        return True, "VISE Luau loader found."
    missing = []
    if not has_loader:
        missing.append("plugins/vise-luau.asi")
    if not ini.is_file():
        missing.append("vise.ini")
    if not scripts.is_dir():
        missing.append("scripts/")
    return False, "VISE is not fully installed beside this runner. Missing: " + ", ".join(missing)


def detect_target(exe: Path) -> str:
    folder_text = str(exe.parent).casefold()
    version_file = next((p for p in (exe.parent / "installed-version.txt", exe.parent.parent / "installed-version.txt") if p.is_file()), exe.parent / "installed-version.txt")
    if version_file.is_file():
        try:
            version = version_file.read_text(encoding="utf-8", errors="ignore").strip()
        except OSError:
            version = ""
        if version == "0.9.1":
            return "LMB 0.9.1 (Americas Launcher layout)"
        if version:
            return f"LMB {version}"
    if "larp-more-better" in folder_text or (exe.parent / "larp-launcher.exe").exists() or (exe.parent.parent / "larp-launcher.exe").exists():
        return "LMB"
    if "larpcity" in folder_text or "cnf-larp" in folder_text or (exe.parent.parent / "series-x.cmd").exists():
        return "LarpCity / CNF-Larp"
    return "Larp-compatible runner"


class Installer(tk.Tk):
    def __init__(self) -> None:
        super().__init__()
        self.title("Le Guys — Install, Update, or Uninstall")
        self.geometry("760x520")
        self.minsize(680, 470)
        self.runner = tk.StringVar()
        self.target = tk.StringVar(value="Detect automatically")
        self.status = tk.StringVar(value="Choose the runner executable used to launch the game.")
        self.report_callback_exception = self._report_callback_exception
        self._build_ui()

    def _report_callback_exception(self, exc, value, tb) -> None:
        LOGGER.error("Unhandled installer UI error", exc_info=(exc, value, tb))
        messagebox.showerror("Le Guys installer error", f"Something unexpected failed. Details are in:\n{LOG_DIR / 'installer.log'}")

    def _open_logs(self) -> None:
        try:
            LOG_DIR.mkdir(parents=True, exist_ok=True)
            if hasattr(os, "startfile"):
                os.startfile(str(LOG_DIR))
            else:
                subprocess.Popen(["explorer", str(LOG_DIR)])
            LOGGER.info("Opened diagnostic log folder")
        except OSError:
            LOGGER.exception("Could not open diagnostic log folder")
            messagebox.showinfo("Diagnostic logs", f"Installer log: {LOG_DIR / 'installer.log'}")

    def _build_ui(self) -> None:
        root = ttk.Frame(self, padding=20)
        root.pack(fill="both", expand=True)
        ttk.Label(root, text="Le Guys", font=("Segoe UI", 24, "bold")).pack(anchor="w")
        ttk.Label(root, text="Race creator and event mod for GTA VI", font=("Segoe UI", 10)).pack(anchor="w", pady=(0, 16))

        tabs = ttk.Notebook(root)
        tabs.pack(fill="both", expand=True)
        install = ttk.Frame(tabs, padding=16)
        settings = ttk.Frame(tabs, padding=16)
        tabs.add(install, text="Install / Update")
        tabs.add(settings, text="Settings")

        ttk.Label(install, text="1. Select the runner .exe you use to start the game").grid(row=0, column=0, sticky="w")
        ttk.Entry(install, textvariable=self.runner).grid(row=1, column=0, sticky="ew", pady=(6, 4))
        ttk.Button(install, text="Choose runner .exe…", command=self._choose_runner).grid(row=1, column=1, padx=(8, 0))
        ttk.Label(install, text="Runtime detected").grid(row=2, column=0, sticky="w", pady=(12, 2))
        ttk.Entry(install, textvariable=self.target, state="readonly").grid(row=3, column=0, sticky="ew")

        ttk.Label(install, textvariable=self.status, wraplength=650).grid(row=4, column=0, columnspan=2, sticky="w", pady=(14, 8))
        buttons = ttk.Frame(install)
        buttons.grid(row=5, column=0, columnspan=2, sticky="w", pady=(8, 0))
        ttk.Button(buttons, text="Check setup", command=self._check).pack(side="left")
        ttk.Button(buttons, text="How to install VISE", command=self._vise_help).pack(side="left", padx=8)
        ttk.Button(buttons, text="Install / Update Le Guys", command=self._install).pack(side="left", padx=8)
        ttk.Button(buttons, text="Open Race Editor", command=self._open_race_editor).pack(side="left")
        ttk.Button(buttons, text="Uninstall Le Guys", command=self._uninstall).pack(side="left", padx=(8, 0))
        install.columnconfigure(0, weight=1)

        ttk.Label(settings, text="Race settings are edited in-game. The race editor will let you create, name, save, and test routes.", wraplength=620).pack(anchor="w")
        ttk.Label(settings, text="The installer does not change game files, saves, or other mods.", wraplength=620).pack(anchor="w", pady=(10, 0))
        ttk.Button(settings, text="Open diagnostic logs", command=self._open_logs).pack(anchor="w", pady=(16, 4))
        ttk.Label(settings, text=f"Installer log folder: {LOG_DIR}", wraplength=620).pack(anchor="w")

    def _choose_runner(self) -> None:
        chosen = filedialog.askopenfilename(
            title="Select the runner you use to launch the game",
            filetypes=[("Runner executable", "*.exe"), ("All files", "*.*")],
        )
        if chosen:
            LOGGER.info("Runner selected: %s", chosen)
            self.runner.set(chosen)
            self.target.set(detect_target(Path(chosen)))
            self._check()

    def _open_race_editor(self) -> None:
        if getattr(sys, "frozen", False):
            editor = Path(sys.executable).resolve().with_name("LeGuys-Race-Editor.exe")
            command = [str(editor)]
        else:
            editor = Path(__file__).resolve().parents[1] / "editor" / "LeGuysRaceEditor.py"
            command = [sys.executable, str(editor)]
        if not editor.is_file():
            messagebox.showerror("Race Editor missing", f"Le Guys Race Editor was not found:\\n{editor}\\n\\nDownload the complete Le Guys package again.")
            return
        raw = self.runner.get().strip().strip('"')
        if raw and Path(raw).is_file():
            command.extend(["--storage-file", str(Path(raw).resolve().parent / "scripts" / ".data" / "leguys_race.json")])
        try:
            LOGGER.info("Starting race editor: %s", editor)
            subprocess.Popen(command, cwd=str(editor.parent))
        except OSError as exc:
            LOGGER.exception("Could not start race editor")
            messagebox.showerror("Race Editor could not start", str(exc))

    def _selected(self) -> Path | None:
        raw = self.runner.get().strip().strip('"')
        if not raw:
            messagebox.showwarning("Choose your runner", "Click “Choose runner .exe…” and select the .exe you normally use to launch the game.")
            return None
        p = Path(raw)
        if not p.is_file() or p.suffix.casefold() != ".exe":
            messagebox.showerror("Runner not found", "That file does not look like an existing .exe. Select the runner executable, usually larp.exe.")
            return None
        return p.resolve()

    def _check(self) -> bool:
        exe = self._selected()
        if exe is None:
            return False
        runner_dir = exe.parent
        ok, detail = find_vise(runner_dir)
        self.target.set(detect_target(exe))
        build_files = [runner_dir / "BUILD.txt", runner_dir / "version.json", runner_dir / "installed-version.txt", runner_dir.parent / "BUILD.txt"]
        build_text = next((p.read_text(encoding="utf-8", errors="ignore") for p in build_files if p.is_file()), "")
        build_known = SUPPORTED_BUILD in build_text
        build_note = f"Game build {SUPPORTED_BUILD} identified." if build_known else f"Build not confirmed from nearby version files; expected game build {SUPPORTED_BUILD}."
        if ok:
            installed = manifest_path(exe).is_file()
            if installed:
                install_note = (
                    f" Existing Le Guys install found: clicking Install / Update replaces the script in place "
                    f"and keeps its saved route data. Target: {runner_dir / MOD_RELATIVE}"
                )
            else:
                install_note = f" Fresh install target: {runner_dir / MOD_RELATIVE}"
            self.status.set(f"Runner: {exe}\n{detail} {build_note}{install_note}")
            LOGGER.info("Setup check passed for %s (%s)", exe, detect_target(exe))
            return True
        self.status.set(f"Runner: {exe}\n{detail} {build_note}")
        LOGGER.warning("Setup check failed for %s: %s", exe, detail)
        messagebox.showwarning(
            "VISE is needed",
            f"{detail}\n\nInstall VISE for this runner first, then choose this same .exe again. Le Guys will not replace loader files.",
        )
        return False

    def _vise_help(self) -> None:
        exe = Path(self.runner.get().strip().strip('"')) if self.runner.get().strip() else None
        target = detect_target(exe) if exe and exe.is_file() else self.target.get()
        if target.startswith("LMB 0.9.1"):
            steps = (
                "For LMB 0.9.1 from Americas Launcher:\n"
                "1. Choose the actual larp.exe that Americas Launcher runs. In 0.9.1 Moonshot layouts this may be at the LMB install root, not inside bin.\n"
                "2. Some 0.9.1 launcher installs put VISE in bin even though the runner is at the root. Le Guys checks only beside the selected runner because a misplaced copy will not load.\n"
                "3. Use the official VISE Windows Runner Bundle and Install-VISE.cmd. Select the exact folder containing the larp.exe from step 1.\n"
                "4. Launch that runner once, close the game, then select the same larp.exe here and click Check setup again."
            )
        elif target.startswith("LMB"):
            steps = (
                "For LMB 0.8.1:\n"
                "1. Select the larp.exe inside the LMB 0.8.1 install's bin folder.\n"
                "2. In the LMB launcher, open Mods → VISE and install/update VISE with its Luau script loader enabled.\n"
                "3. Launch that runner once, close the game, then select the same larp.exe here and click Check setup again.\n"
                "4. If the launcher does not install VISE, use the official VISE Windows Runner Bundle and target the folder containing that larp.exe."
            )
        else:
            steps = (
                "For LarpCity / CNF-Larp:\n"
                "1. Download the Windows x64 VISE Runner Bundle from the official releases page.\n"
                "2. Extract the full bundle and run Install-VISE.cmd.\n"
                "3. When asked for the runner folder, select the folder containing the larp.exe you use (usually Larp\\\\bin).\n"
                "4. Launch that runner once, close the game, then return here and choose the same larp.exe again.\n\n"
                "VISE should place vise.ini, plugins\\\\vise-luau.asi, and scripts\\\\ beside the selected runner."
            )
        messagebox.showinfo("Install VISE for Le Guys", steps + "\n\nOfficial VISE releases: " + VISE_RELEASES_URL)
        if messagebox.askyesno("Open official VISE releases?", "Open the official VISE release page in your browser?"):
            webbrowser.open(VISE_RELEASES_URL)

    def _install(self) -> None:
        exe = self._selected()
        if exe is None:
            return
        LOGGER.info("Install/update requested for runner %s", exe)
        ok, detail = find_vise(exe.parent)
        if not ok:
            LOGGER.warning("Install stopped because VISE was not found: %s", detail)
            self._check()
            return
        source = payload_path()
        if not source.is_file():
            LOGGER.error("Installer payload missing: %s", source)
            messagebox.showerror("Installer package incomplete", f"Le Guys payload is missing:\n{source}\n\nRe-download the complete installer package.")
            return

        target = exe.parent / MOD_RELATIVE
        manifest_file = manifest_path(exe)
        is_update = manifest_file.is_file()
        mode = "UPDATE IN PLACE" if is_update else "FRESH INSTALL"
        saved_data_note = (
            "Your saved route data stays in scripts\\.data."
            if is_update
            else "Le Guys will create only its script and its own small install record."
        )
        preview = (
            f"Runtime: {detect_target(exe)}\nRunner: {exe}\n\n"
            f"Action: {mode}\nLe Guys file: {target}\n\n"
            f"{saved_data_note} Existing VISE and other mods are left alone. Continue?"
        )
        if not messagebox.askyesno("Confirm Le Guys install/update", preview):
            LOGGER.info("User cancelled install/update for %s", exe)
            return
        manifest_file.parent.mkdir(parents=True, exist_ok=True)
        backup = None
        previous_manifest = {}
        if manifest_file.exists():
            try:
                previous_manifest = json.loads(manifest_file.read_text(encoding="utf-8"))
                old_backup = previous_manifest.get("backup")
                if old_backup and Path(old_backup).is_file():
                    backup = Path(old_backup)
                    LOGGER.info("Reusing existing backup: %s", backup)
                previous_target = Path(previous_manifest.get("installed_file", ""))
                previous_hash = previous_manifest.get("installed_sha256")
                if previous_target == exe.parent / MOD_RELATIVE and previous_target.is_file() and previous_hash and sha256(previous_target) != previous_hash:
                    messagebox.showerror(
                        "Le Guys file changed",
                        "The installed Le Guys file was edited after installation. I won't overwrite it. Uninstall this copy first or restore its original Le Guys file, then try the update again.",
                    )
                    return
            except (OSError, ValueError, TypeError):
                messagebox.showerror("Install record damaged", "The existing Le Guys install record cannot be read. Nothing was changed.")
                return

        target.parent.mkdir(parents=True, exist_ok=True)
        if target.exists() and backup is None:
            backup_dir = STATE_DIR / "backups" / manifest_file.stem
            backup_dir.mkdir(parents=True, exist_ok=True)
            backup = backup_dir / f"{MOD_NAME}.original"
            shutil.copy2(target, backup)
            LOGGER.info("Backed up existing script to %s", backup)

        temp_path = target.with_name(target.name + ".leguys-tmp")
        try:
            shutil.copyfile(source, temp_path)
            os.replace(temp_path, target)
            record = {
                "schema": 1,
                "runtime": detect_target(exe),
                "runner": str(exe),
                "installed_file": str(target),
                "installed_sha256": sha256(target),
                "backup": str(backup) if backup else None,
                "installed_utc": datetime.now(timezone.utc).isoformat(),
            }
            manifest_file.write_text(json.dumps(record, indent=2), encoding="utf-8")
            LOGGER.info("Install/update completed: target=%s manifest=%s", target, manifest_file)
        except OSError as exc:
            LOGGER.exception("Install/update failed for %s", target)
            try:
                temp_path.unlink(missing_ok=True)
            except OSError:
                pass
            messagebox.showerror("Install failed", f"Le Guys could not finish installing:\n{exc}\n\nIf a backup was needed, it remains in AppData.")
            return

        messagebox.showinfo(
            "Le Guys installed",
            f"{'Updated' if is_update else 'Installed'} for {detect_target(exe)}.\n\n"
            "The script was replaced in place; no second Le Guys folder was created. "
            "Your saved route data was left in place. Restart the game or hot-reload the script in VISE."
        )

    def _uninstall(self) -> None:
        exe = self._selected()
        if exe is None:
            return
        LOGGER.info("Uninstall requested for runner %s", exe)
        record_path = manifest_path(exe)
        if not record_path.is_file():
            target = exe.parent / MOD_RELATIVE
            if target.is_file() and is_leguys_script(target):
                LOGGER.warning("Found recognized orphaned Le Guys script without manifest: %s", target)
                data_file = exe.parent / "scripts" / ".data" / "leguys_race.json"
                if not messagebox.askyesno(
                    "Remove leftover Le Guys files?",
                    "A Le Guys script was found for this runner, but its installer record is missing. "
                    "This can happen if an older uninstall restored a Le Guys backup.\n\n"
                    f"Script: {target}\n"
                    f"Saved route data: {data_file}\n\n"
                    "Remove the recognized Le Guys script and its route data? Other scripts and VISE will be left alone.",
                ):
                    return
                try:
                    target.unlink(missing_ok=True)
                    data_file.unlink(missing_ok=True)
                    LOGGER.info("Removed recognized orphan script and route data: %s", target)
                except OSError as exc:
                    LOGGER.exception("Could not remove recognized orphan script: %s", target)
                    messagebox.showerror("Uninstall incomplete", f"Could not remove the leftover Le Guys files:\n{exc}")
                    return
                messagebox.showinfo(
                    "Le Guys removed",
                    "The recognized leftover Le Guys script and its route data were removed. Other scripts and VISE were left alone.",
                )
            else:
                messagebox.showinfo("Le Guys not installed", "There is no Le Guys install record or recognized Le Guys script for this runner.")
            return
        try:
            record = json.loads(record_path.read_text(encoding="utf-8"))
            target = Path(record["installed_file"])
            expected_target = exe.parent / MOD_RELATIVE
            if target.resolve() != expected_target.resolve():
                raise ValueError("The recorded script path does not match the selected runner.")
            backup_text = record.get("backup")
            backup = Path(backup_text) if backup_text else None
            data_file = exe.parent / "scripts" / ".data" / "leguys_race.json"
            installed_hash = record.get("installed_sha256")
        except (OSError, ValueError, KeyError, TypeError) as exc:
            LOGGER.exception("Install record is invalid: %s", record_path)
            messagebox.showerror("Install record damaged", f"Cannot safely uninstall because the install record is invalid:\n{exc}")
            return

        backup_root = (STATE_DIR / "backups" / record_path.stem).resolve()
        if backup is not None:
            try:
                if backup.resolve().parent != backup_root or backup.name != f"{MOD_NAME}.original":
                    raise ValueError("The recorded backup path is outside Le Guys' own backup folder.")
            except (OSError, ValueError) as exc:
                LOGGER.exception("Backup path failed safety check: %s", backup)
                messagebox.showerror("Install record damaged", f"Cannot safely process the backup path:\n{exc}")
                return

        edited_install = target.is_file() and installed_hash and sha256(target) != installed_hash
        recovery_file = STATE_DIR / "recovery" / record_path.stem / f"{MOD_NAME}.pre-uninstall"
        backup_is_leguys = backup is not None and backup.is_file() and is_leguys_script(backup)
        old_leguys_recovery = STATE_DIR / "recovery" / record_path.stem / f"{MOD_NAME}.previous-leguys"
        restore_backup = backup is not None and backup.is_file() and not backup_is_leguys

        if backup_is_leguys:
            restore_note = (
                " An older Le Guys copy was found in the backup. It will be saved under AppData\\LeGuys\\recovery, "
                "not restored as an active script."
            )
        elif restore_backup:
            restore_note = " The non-Le Guys script that existed before installation will be restored."
        else:
            restore_note = " No prior script will be restored."
        LOGGER.info("Uninstall inspection: target=%s edited=%s prior_leguys=%s restore_other=%s", target, bool(edited_install), backup_is_leguys, restore_backup)

        if not messagebox.askyesno(
            "Confirm complete uninstall",
            "Remove Le Guys from this runner?\n\n"
            f"Script: {target}\n"
            f"Saved route data: {data_file}\n\n"
            "The Le Guys script, its saved route data, its installer record, and Le Guys' backup copy will be removed. "
            + restore_note
            + (f"The installed script has changed since install, so a recovery copy will be saved first at:\n{recovery_file}\n\n" if edited_install else "")
            + "VISE and other mods will stay in place.",
        ):
            return

        try:
            if edited_install:
                recovery_file.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(target, recovery_file)
            if backup_is_leguys:
                old_leguys_recovery.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(backup, old_leguys_recovery)
                if target.is_file():
                    target.unlink()
            elif restore_backup:
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(backup, target)
            elif target.is_file():
                target.unlink()

            data_file.unlink(missing_ok=True)
            if backup is not None:
                backup.unlink(missing_ok=True)
                try:
                    backup.parent.rmdir()
                except OSError:
                    pass
            record_path.unlink(missing_ok=True)
            if not any(MANIFEST_DIR.glob("*.json")):
                (STATE_DIR / "races.json").unlink(missing_ok=True)

            for folder in (data_file.parent, record_path.parent, STATE_DIR / "backups", STATE_DIR):
                try:
                    folder.rmdir()
                except OSError:
                    pass
        except OSError as exc:
            LOGGER.exception("Uninstall failed for target %s", target)
            messagebox.showerror(
                "Uninstall incomplete",
                f"Could not finish removing Le Guys:\n{exc}\n\n"
                "Any remaining Le Guys file or backup was left for recovery.",
            )
            return

        messagebox.showinfo(
            "Le Guys removed",
            "Le Guys was removed completely. Its script, saved route data, and installer backup were removed. "
            + (" The non-Le Guys script that existed before Le Guys was restored." if restore_backup else "")
            + (f" An older Le Guys copy was preserved at {old_leguys_recovery}." if backup_is_leguys else "")
            + (f" The edited installed script was preserved at {recovery_file}." if edited_install else "")
            + " VISE and other mods were left alone.",
        )
        LOGGER.info("Uninstall completed for %s", exe)

if __name__ == "__main__":
    Installer().mainloop()
