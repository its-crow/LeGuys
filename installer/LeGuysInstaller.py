"""Le Guys Windows installer UI scaffold.

The installer is deliberately separate from the in-game mod. Runtime-specific
payload installation is added once LMB and LarpCity loaders are verified.
"""
from __future__ import annotations

import json
import os
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

APP_NAME = "Le Guys"
CONFIG_PATH = Path(os.environ.get("APPDATA", Path.home())) / "LeGuys" / "settings.json"


class Installer(tk.Tk):
    def __init__(self) -> None:
        super().__init__()
        self.title("Le Guys — Installer")
        self.geometry("760x520")
        self.minsize(680, 460)
        self.config_data = self._load_config()
        self.target = tk.StringVar(value=self.config_data.get("target", "LarpCity"))
        self.install_path = tk.StringVar(value=self.config_data.get("install_path", ""))
        self.status = tk.StringVar(value="Choose a runtime and confirm its install folder.")
        self._build_ui()
        self._detect_known_folders()

    def _build_ui(self) -> None:
        outer = ttk.Frame(self, padding=18)
        outer.pack(fill="both", expand=True)
        ttk.Label(outer, text="Le Guys", font=("Segoe UI", 22, "bold")).pack(anchor="w")
        ttk.Label(outer, text="Endurance racing for Leonida").pack(anchor="w", pady=(0, 14))
        tabs = ttk.Notebook(outer)
        tabs.pack(fill="both", expand=True)
        install = ttk.Frame(tabs, padding=16)
        settings = ttk.Frame(tabs, padding=16)
        tabs.add(install, text="Install / Update")
        tabs.add(settings, text="Settings")

        ttk.Label(install, text="Game runtime").grid(row=0, column=0, sticky="w")
        ttk.Combobox(install, textvariable=self.target, values=("LMB", "LarpCity"), state="readonly", width=24).grid(row=1, column=0, sticky="w", pady=(4, 14))
        ttk.Label(install, text="Runtime folder").grid(row=2, column=0, sticky="w")
        ttk.Entry(install, textvariable=self.install_path).grid(row=3, column=0, sticky="ew", pady=4)
        ttk.Button(install, text="Browse…", command=self._browse).grid(row=3, column=1, padx=(8, 0))
        ttk.Button(install, text="Detect installations", command=self._detect_known_folders).grid(row=4, column=0, sticky="w", pady=(6, 12))
        ttk.Label(install, textvariable=self.status, wraplength=650).grid(row=5, column=0, columnspan=2, sticky="w", pady=4)
        actions = ttk.Frame(install)
        actions.grid(row=6, column=0, columnspan=2, sticky="w", pady=(14, 0))
        ttk.Button(actions, text="Preview changes", command=self._preview).pack(side="left")
        ttk.Button(actions, text="Install / Update", command=self._install).pack(side="left", padx=8)
        ttk.Button(actions, text="Repair / Uninstall…", command=self._maintenance).pack(side="left")
        install.columnconfigure(0, weight=1)

        ttk.Label(settings, text="Race settings will live here: classes, damage, fuel, tire wear, and pit-stop rules.", wraplength=620).pack(anchor="w")
        ttk.Label(settings, text="Installer updates and mod updates will be checked separately.", wraplength=620).pack(anchor="w", pady=(10, 0))

    def _candidate_paths(self) -> list[Path]:
        local = Path(os.environ.get("LOCALAPPDATA", Path.home()))
        return [local / "Larp", local / "larp", local / "CNF-Larp-Community", local / "LarpMoreBetter"]

    def _detect_known_folders(self) -> None:
        current = Path(self.install_path.get()) if self.install_path.get() else None
        if current and current.is_dir():
            self.status.set(f"Selected folder exists: {current}")
            return
        found = next((p for p in self._candidate_paths() if p.is_dir()), None)
        if found:
            self.install_path.set(str(found))
            self.status.set(f"Possible install found: {found}. Verify it matches {self.target.get()} before continuing.")
        else:
            self.status.set("No known folder found. Use Browse to select the runtime folder.")

    def _browse(self) -> None:
        chosen = filedialog.askdirectory(title=f"Select {self.target.get()} runtime folder")
        if chosen:
            self.install_path.set(chosen)
            self.status.set(f"Selected: {chosen}. Runtime validation will be added before file installation.")

    def _preview(self) -> None:
        messagebox.showinfo("Install preview", "The installer UI is in place. Runtime detection and the mod payload must be validated before files can be installed.")

    def _install(self) -> None:
        self.config_data.update(target=self.target.get(), install_path=self.install_path.get())
        self._save_config()
        messagebox.showinfo("Le Guys", "Selection saved. No game files were changed; install actions will be enabled after loader compatibility is confirmed.")

    def _maintenance(self) -> None:
        messagebox.showinfo("Maintenance", "Repair and uninstall will be enabled after the installer records a verified install manifest.")

    def _load_config(self) -> dict:
        try:
            return json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}

    def _save_config(self) -> None:
        CONFIG_PATH.parent.mkdir(parents=True, exist_ok=True)
        CONFIG_PATH.write_text(json.dumps(self.config_data, indent=2), encoding="utf-8")


if __name__ == "__main__":
    Installer().mainloop()
