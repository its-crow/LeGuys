"""Le Guys route editor: manage named routes and export one to VISE storage."""
from __future__ import annotations

import argparse
import json
import logging
import os
import subprocess
import tempfile
import uuid
from logging.handlers import RotatingFileHandler
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

APPDATA = Path(os.environ.get("APPDATA", Path.home()))
ARCHIVE = APPDATA / "LeGuys" / "races.json"
LOG_DIR = APPDATA / "LeGuys" / "logs"
ROUTE_PREFIX = "leguys.route.v1."
RACE_PREFIX = "leguys.race.v1."


def configure_logging() -> logging.Logger:
    logger = logging.getLogger("leguys.editor")
    logger.setLevel(logging.INFO)
    if logger.handlers:
        return logger
    log_path = LOG_DIR / "editor.log"
    try:
        LOG_DIR.mkdir(parents=True, exist_ok=True)
        handler = RotatingFileHandler(log_path, maxBytes=2_000_000, backupCount=4, encoding="utf-8")
    except OSError:
        fallback_dir = Path(tempfile.gettempdir()) / "LeGuys" / "logs"
        fallback_dir.mkdir(parents=True, exist_ok=True)
        log_path = fallback_dir / "editor.log"
        handler = RotatingFileHandler(log_path, maxBytes=2_000_000, backupCount=4, encoding="utf-8")
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
    logger.addHandler(handler)
    logger.info("Race Editor started; log file: %s", log_path)
    return logger


LOGGER = configure_logging()


def read_route(path: Path) -> list[tuple[float, float, float]]:
    data = json.loads(path.read_text(encoding="utf-8"))
    count = int(data.get(ROUTE_PREFIX + "count", 0))
    if not 2 <= count <= 128:
        raise ValueError("The captured route needs 2–128 points.")
    points = []
    for i in range(1, count + 1):
        raw = data.get(ROUTE_PREFIX + str(i))
        if not isinstance(raw, str):
            raise ValueError(f"Checkpoint {i} is missing.")
        values = tuple(float(part) for part in raw.split(","))
        if len(values) != 3 or not all(abs(value) < 10_000_000 for value in values):
            raise ValueError(f"Checkpoint {i} has invalid coordinates.")
        points.append(values)
    return points


class RaceEditor(tk.Tk):
    def __init__(self, storage_file: Path | None) -> None:
        super().__init__()
        self.title("Le Guys — Race Editor")
        self.geometry("980x650")
        self.minsize(820, 540)
        self.archive_file = ARCHIVE
        self.storage_file = storage_file
        self.races: list[dict] = []
        self.points: list[tuple[float, float, float]] = []
        self.stops: list[dict] = []
        self.name = tk.StringVar()
        self.activation = tk.StringVar(value="Manual start (K)")
        self.laps = tk.StringVar(value="1")
        self.nav_guidance = tk.BooleanVar(value=True)
        self.close_traffic = tk.BooleanVar(value=True)
        self.barricades = tk.BooleanVar(value=True)
        self.police = tk.BooleanVar(value=False)
        self.stop_name = tk.StringVar(value="Fuel and service")
        self.stop_kind = tk.StringVar(value="Gas station")
        self.status = tk.StringVar(value="Open the VISE route data file to import the points you recorded in game.")
        self.report_callback_exception = self._report_callback_exception
        self._build()
        self._load_archive()
        self._refresh_races()
        if storage_file and storage_file.is_file():
            self._import_route(storage_file, quiet=True)

    def _report_callback_exception(self, exc, value, tb) -> None:
        LOGGER.error("Unhandled editor UI error", exc_info=(exc, value, tb))
        messagebox.showerror("Race Editor error", f"Something unexpected failed. Details are in:\n{LOG_DIR / 'editor.log'}")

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
            messagebox.showinfo("Diagnostic logs", f"Editor log: {LOG_DIR / 'editor.log'}")

    def _build(self) -> None:
        outer = ttk.Frame(self, padding=12)
        outer.pack(fill="both", expand=True)
        bar = ttk.Frame(outer)
        bar.pack(fill="x")
        ttk.Button(bar, text="Open captured route…", command=self._choose_route).pack(side="left")
        ttk.Button(bar, text="Refresh from game data", command=self._refresh_from_game).pack(side="left", padx=8)
        ttk.Button(bar, text="Save race library", command=self._save_archive).pack(side="left", padx=8)
        ttk.Button(bar, text="Open diagnostic logs", command=self._open_logs).pack(side="left", padx=8)
        ttk.Label(bar, text=f"Race library: {self.archive_file}").pack(side="left", padx=10)

        body = ttk.Panedwindow(outer, orient="horizontal")
        body.pack(fill="both", expand=True, pady=(12, 8))
        left = ttk.Frame(body, padding=(0, 0, 10, 0))
        right = ttk.Frame(body, padding=(10, 0, 0, 0))
        body.add(left, weight=1)
        body.add(right, weight=2)

        ttk.Label(left, text="Named races").pack(anchor="w")
        self.race_list = tk.Listbox(left, height=20, exportselection=False)
        self.race_list.pack(fill="both", expand=True, pady=5)
        self.race_list.bind("<<ListboxSelect>>", self._select_race)
        race_buttons = ttk.Frame(left)
        race_buttons.pack(fill="x")
        ttk.Button(race_buttons, text="Save as new", command=self._save_new).pack(side="left")
        ttk.Button(race_buttons, text="Update", command=self._update_selected).pack(side="left", padx=4)
        ttk.Button(race_buttons, text="Delete", command=self._delete_selected).pack(side="left")

        form = ttk.LabelFrame(right, text="Race details", padding=10)
        form.pack(fill="x")
        ttk.Label(form, text="Name").grid(row=0, column=0, sticky="w")
        ttk.Entry(form, textvariable=self.name, width=42).grid(row=0, column=1, sticky="ew", padx=8)
        ttk.Label(form, text="Start trigger").grid(row=1, column=0, sticky="w", pady=(6, 0))
        ttk.Combobox(form, textvariable=self.activation, state="readonly", values=("Manual start (K)", "At start line (E)"), width=22).grid(row=1, column=1, sticky="w", padx=8, pady=(6, 0))
        ttk.Label(form, text="Laps").grid(row=2, column=0, sticky="w", pady=(6, 0))
        ttk.Spinbox(form, from_=1, to=99, textvariable=self.laps, width=6).grid(row=2, column=1, sticky="w", padx=8, pady=(6, 0))
        options = ttk.Frame(form)
        options.grid(row=3, column=0, columnspan=2, sticky="w", pady=(8, 0))
        ttk.Checkbutton(options, text="GPS guidance to next checkpoint", variable=self.nav_guidance).pack(side="left")
        ttk.Checkbutton(options, text="Block new traffic spawns near course", variable=self.close_traffic).pack(side="left", padx=(10, 0))
        scene = ttk.Frame(form)
        scene.grid(row=4, column=0, columnspan=2, sticky="w", pady=(4, 0))
        ttk.Checkbutton(scene, text="Plan barricades at route points", variable=self.barricades).pack(side="left")
        ttk.Checkbutton(scene, text="Plan police / emergency staging", variable=self.police).pack(side="left", padx=(10, 0))
        ttk.Label(form, text="Scene presets are saved with the race; streamed barrier and vehicle assets are the next integration step.", wraplength=690).grid(row=5, column=0, columnspan=2, sticky="w", pady=(4, 0))
        form.columnconfigure(1, weight=1)

        content = ttk.Panedwindow(right, orient="horizontal")
        content.pack(fill="both", expand=True, pady=(10, 0))
        points_box = ttk.LabelFrame(content, text="Route points: first is start, last is finish", padding=8)
        map_box = ttk.LabelFrame(content, text="Route preview (local coordinate plot)", padding=8)
        content.add(points_box, weight=1)
        content.add(map_box, weight=2)
        self.point_list = tk.Listbox(points_box, exportselection=False)
        self.point_list.pack(fill="both", expand=True)
        point_buttons = ttk.Frame(points_box)
        point_buttons.pack(fill="x", pady=(6, 0))
        ttk.Button(point_buttons, text="↑", width=3, command=lambda: self._move_point(-1)).pack(side="left")
        ttk.Button(point_buttons, text="↓", width=3, command=lambda: self._move_point(1)).pack(side="left", padx=4)
        ttk.Button(point_buttons, text="Remove point", command=self._remove_point).pack(side="left")
        stops_box = ttk.LabelFrame(points_box, text="Pit stops (attached to a route point)", padding=6)
        stops_box.pack(fill="x", pady=(8, 0))
        ttk.Entry(stops_box, textvariable=self.stop_name, width=24).pack(fill="x")
        stop_row = ttk.Frame(stops_box)
        stop_row.pack(fill="x", pady=(4, 0))
        self.stop_kind_box = ttk.Combobox(stop_row, textvariable=self.stop_kind, state="readonly", values=("Gas station", "Custom pit stop", "Tire change", "Service / repair"), width=17)
        self.stop_kind_box.pack(side="left")
        ttk.Button(stop_row, text="Add at selected point", command=self._add_stop).pack(side="left", padx=4)
        ttk.Button(stop_row, text="Remove stop", command=self._remove_stop).pack(side="left")
        self.stop_list = tk.Listbox(stops_box, height=4, exportselection=False)
        self.stop_list.pack(fill="x", pady=(4, 0))
        self.canvas = tk.Canvas(map_box, background="#101820", highlightthickness=0, width=440, height=340)
        self.canvas.pack(fill="both", expand=True)
        ttk.Button(right, text="Export selected race to VISE storage…", command=self._export_selected).pack(anchor="w", pady=(8, 0))
        ttk.Label(outer, textvariable=self.status, wraplength=930).pack(fill="x", pady=(6, 0))

    def _load_archive(self) -> None:
        try:
            if self.archive_file.is_file():
                data = json.loads(self.archive_file.read_text(encoding="utf-8"))
                if data.get("schema") != "le-guys-races-v1" or not isinstance(data.get("races"), list):
                    raise ValueError("Unrecognized race library format.")
                self.races = data["races"]
        except (OSError, ValueError, TypeError) as exc:
            LOGGER.exception("Could not load race library %s", self.archive_file)
            messagebox.showerror("Race library could not be opened", str(exc))
            self.races = []

    def _save_archive(self) -> None:
        try:
            self.archive_file.parent.mkdir(parents=True, exist_ok=True)
            data = {"schema": "le-guys-races-v1", "races": self.races}
            temp = self.archive_file.with_suffix(".json.tmp")
            temp.write_text(json.dumps(data, indent=2), encoding="utf-8")
            temp.replace(self.archive_file)
            self.status.set(f"Saved {len(self.races)} race(s) to {self.archive_file}")
            LOGGER.info("Saved race library with %d races to %s", len(self.races), self.archive_file)
        except OSError as exc:
            LOGGER.exception("Could not save race library %s", self.archive_file)
            messagebox.showerror("Save failed", str(exc))

    def _choose_route(self) -> None:
        selected = filedialog.askopenfilename(title="Choose scripts/.data/leguys_race.json", filetypes=[("VISE route storage", "leguys_race.json"), ("JSON files", "*.json")])
        if selected:
            self._import_route(Path(selected))

    def _refresh_from_game(self) -> None:
        if self.storage_file is None:
            self._choose_route()
            return
        self._import_route(self.storage_file)

    def _import_route(self, path: Path, quiet: bool = False) -> None:
        try:
            self.points = read_route(path)
            self.stops = []
            self.storage_file = path
            self._refresh_points()
            self._refresh_stops()
            self.status.set(f"Imported {len(self.points)} saved route point(s) from {path}. The first point is the start; the last is the finish.")
            LOGGER.info("Imported route points=%d path=%s", len(self.points), path)
        except (OSError, ValueError, TypeError) as exc:
            LOGGER.exception("Could not import route from %s", path)
            if not quiet:
                messagebox.showerror("Route import failed", str(exc))

    def _refresh_races(self) -> None:
        self.race_list.delete(0, "end")
        for race in self.races:
            points = race.get("points", [])
            self.race_list.insert("end", f"{race.get('name', 'Untitled')}  ({len(points)} points)")

    def _refresh_points(self) -> None:
        self.point_list.delete(0, "end")
        count = len(self.points)
        for i, (x, y, z) in enumerate(self.points, 1):
            kind = "START" if i == 1 else "FINISH" if i == count else f"CP {i - 1}"
            self.point_list.insert("end", f"{i:03d}  {kind:<6}  X {x:9.2f}  Y {y:9.2f}  Z {z:7.2f}")
        self._draw_preview()
        self._refresh_stops()

    def _draw_preview(self) -> None:
        canvas = self.canvas
        canvas.delete("all")
        if not self.points:
            canvas.create_text(220, 170, text="Import a captured route", fill="#d8e5ef", font=("Segoe UI", 13))
            return
        width, height = max(canvas.winfo_width(), 440), max(canvas.winfo_height(), 340)
        xs, ys = [p[0] for p in self.points], [p[1] for p in self.points]
        min_x, max_x = min(xs), max(xs)
        min_y, max_y = min(ys), max(ys)
        span_x, span_y = max(max_x - min_x, 1.0), max(max_y - min_y, 1.0)
        margin = 32
        scale = min((width - 2 * margin) / span_x, (height - 2 * margin) / span_y)
        coords = [(margin + (x - min_x) * scale, height - margin - (y - min_y) * scale) for x, y, _ in self.points]
        if len(coords) > 1:
            for a, b in zip(coords, coords[1:]):
                canvas.create_line(*a, *b, fill="#47c7ff", width=3)
        for i, (x, y) in enumerate(coords):
            color = "#36dc82" if i == 0 else "#ff5268" if i == len(coords) - 1 else "#36c5ff"
            canvas.create_oval(x - 6, y - 6, x + 6, y + 6, fill=color, outline="white", width=1)
            canvas.create_text(x + 10, y - 10, text="S" if i == 0 else "F" if i == len(coords) - 1 else str(i), fill="white", anchor="w")

    def _selected_index(self) -> int | None:
        selection = self.race_list.curselection()
        return selection[0] if selection else None

    def _select_race(self, _event=None) -> None:
        index = self._selected_index()
        if index is None:
            return
        race = self.races[index]
        self.name.set(race.get("name", ""))
        self.activation.set("At start line (E)" if race.get("trigger") == "start_line" else "Manual start (K)")
        self.laps.set(str(race.get("laps", 1)))
        self.points = [tuple(map(float, point)) for point in race.get("points", [])]
        self.stops = [dict(stop) for stop in race.get("stops", []) if isinstance(stop, dict)]
        self.nav_guidance.set(bool(race.get("nav_guidance", True)))
        self.close_traffic.set(bool(race.get("close_traffic", True)))
        self.barricades.set(bool(race.get("barricades", True)))
        self.police.set(bool(race.get("police", False)))
        self._refresh_points()

    def _race_from_form(self, race_id: str | None = None) -> dict:
        name = self.name.get().strip()
        if not name:
            raise ValueError("Give this race a name first.")
        if len(self.points) < 2:
            raise ValueError("Import a route with at least a start and finish first.")
        laps = int(self.laps.get())
        if not 1 <= laps <= 99:
            raise ValueError("Laps must be between 1 and 99.")
        return {
            "id": race_id or uuid.uuid4().hex[:12],
            "name": name,
            "trigger": "start_line" if self.activation.get().startswith("At start") else "manual",
            "laps": laps,
            "points": [[round(value, 3) for value in point] for point in self.points],
            "stops": [dict(stop) for stop in self.stops],
            "nav_guidance": bool(self.nav_guidance.get()),
            "close_traffic": bool(self.close_traffic.get()),
            "barricades": bool(self.barricades.get()),
            "police": bool(self.police.get()),
        }

    def _refresh_stops(self) -> None:
        if not hasattr(self, "stop_list"):
            return
        self.stop_list.delete(0, "end")
        for stop in self.stops:
            self.stop_list.insert("end", f"Point {stop['route_index']}: {stop['name']} — {stop['kind']}")

    def _add_stop(self) -> None:
        selection = self.point_list.curselection()
        if not selection:
            messagebox.showinfo("Select route point", "Select the route point where the pit stop belongs.")
            return
        name = self.stop_name.get().strip()
        if not name:
            messagebox.showwarning("Name the stop", "Give this pit stop a name.")
            return
        route_index = selection[0] + 1
        stop = {"route_index": route_index, "name": name, "kind": self.stop_kind.get()}
        existing = next((i for i, item in enumerate(self.stops) if int(item.get("route_index", 0)) == route_index), None)
        if existing is None:
            self.stops.append(stop)
        else:
            self.stops[existing] = stop
        self.stops.sort(key=lambda item: int(item["route_index"]))
        self._refresh_stops()

    def _remove_stop(self) -> None:
        selection = self.stop_list.curselection()
        if selection:
            del self.stops[selection[0]]
            self._refresh_stops()

    def _save_new(self) -> None:
        try:
            self.races.append(self._race_from_form())
            self._save_archive()
            self._refresh_races()
            self.race_list.selection_clear(0, "end")
            self.race_list.selection_set("end")
        except (ValueError, OSError) as exc:
            LOGGER.exception("Could not save new race")
            messagebox.showerror("Race not saved", str(exc))

    def _update_selected(self) -> None:
        index = self._selected_index()
        if index is None:
            messagebox.showinfo("Select a race", "Select a saved race first.")
            return
        try:
            self.races[index] = self._race_from_form(self.races[index].get("id"))
            self._save_archive()
            self._refresh_races()
            self.race_list.selection_set(index)
        except (ValueError, OSError) as exc:
            LOGGER.exception("Could not update selected race")
            messagebox.showerror("Race not updated", str(exc))

    def _delete_selected(self) -> None:
        index = self._selected_index()
        if index is None:
            return
        race = self.races[index]
        if messagebox.askyesno("Delete race", f"Delete '{race.get('name', 'Untitled')}' from the Le Guys race library?"):
            LOGGER.info("Deleting race %s (%s)", race.get("name", "Untitled"), race.get("id", "unknown"))
            del self.races[index]
            self._save_archive()
            self._refresh_races()
            self.name.set("")
            self.points = []
            self._refresh_points()

    def _move_point(self, delta: int) -> None:
        index = self.point_list.curselection()
        if not index:
            return
        i = index[0]
        j = i + delta
        if 0 <= j < len(self.points):
            self.points[i], self.points[j] = self.points[j], self.points[i]
            for stop in self.stops:
                route_index = int(stop.get("route_index", 0))
                if route_index == i + 1:
                    stop["route_index"] = j + 1
                elif route_index == j + 1:
                    stop["route_index"] = i + 1
            self.stops.sort(key=lambda item: int(item["route_index"]))
            self._refresh_points()
            self.point_list.selection_set(j)
            self._refresh_stops()

    def _remove_point(self) -> None:
        index = self.point_list.curselection()
        if not index:
            return
        if len(self.points) <= 2:
            messagebox.showwarning("Keep start and finish", "A route needs at least two points.")
            return
        del self.points[index[0]]
        removed_index = index[0] + 1
        adjusted = []
        for stop in self.stops:
            point_index = int(stop.get("route_index", 0))
            if point_index == removed_index:
                continue
            if point_index > removed_index:
                stop["route_index"] = point_index - 1
            adjusted.append(stop)
        self.stops = adjusted
        self._refresh_points()
        self._refresh_stops()

    def _export_selected(self) -> None:
        index = self._selected_index()
        if index is None:
            messagebox.showinfo("Select a race", "Select a named race to export.")
            return
        selected = filedialog.asksaveasfilename(
            title="Select the VISE leguys_race.json storage file",
            initialdir=str(self.storage_file.parent) if self.storage_file else str(APPDATA),
            initialfile=self.storage_file.name if self.storage_file else "leguys_race.json",
            defaultextension=".json",
            filetypes=[("VISE route storage", "*.json")],
        )
        if not selected:
            return
        path = Path(selected)
        if path.name.casefold() != "leguys_race.json":
            LOGGER.warning("Rejected export target with unexpected filename: %s", path)
            messagebox.showerror("Wrong file", "Choose the VISE scripts/.data/leguys_race.json file.")
            return
        race = self.races[index]
        try:
            store = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
        except (OSError, ValueError) as exc:
            LOGGER.exception("Could not read VISE route storage %s", path)
            messagebox.showerror("Export failed", f"Could not read VISE storage:\n{exc}")
            return
        if not isinstance(store, dict):
            messagebox.showerror("Export failed", "VISE storage must contain a JSON object.")
            return
        points = race["points"]
        for key in [k for k in store if k.startswith(ROUTE_PREFIX)]:
            del store[key]
        store[ROUTE_PREFIX + "count"] = len(points)
        for i, point in enumerate(points, 1):
            store[ROUTE_PREFIX + str(i)] = ",".join(f"{float(value):.3f}" for value in point)
        store[RACE_PREFIX + "name"] = race["name"]
        store[RACE_PREFIX + "trigger"] = race.get("trigger", "manual")
        store[RACE_PREFIX + "laps"] = int(race.get("laps", 1))
        store[RACE_PREFIX + "nav_guidance"] = "1" if race.get("nav_guidance", True) else "0"
        store[RACE_PREFIX + "close_traffic"] = "1" if race.get("close_traffic", True) else "0"
        store[RACE_PREFIX + "barricades"] = "1" if race.get("barricades", True) else "0"
        store[RACE_PREFIX + "police"] = "1" if race.get("police", False) else "0"
        old_stop_keys = [key for key in store if key.startswith(RACE_PREFIX + "stop.") or key == RACE_PREFIX + "stops.count"]
        for key in old_stop_keys:
            del store[key]
        stops = race.get("stops", [])
        store[RACE_PREFIX + "stops.count"] = str(len(stops))
        for stop_i, stop in enumerate(stops, 1):
            base = RACE_PREFIX + f"stop.{stop_i}."
            store[base + "route_index"] = str(int(stop["route_index"]))
            store[base + "name"] = str(stop["name"])
            store[base + "kind"] = str(stop["kind"])
        temp = path.with_name(path.name + ".leguys-tmp")
        try:
            temp.write_text(json.dumps(store, indent=2), encoding="utf-8")
            temp.replace(path)
        except OSError as exc:
            LOGGER.exception("Could not write VISE route storage %s", path)
            temp.unlink(missing_ok=True)
            messagebox.showerror("Export failed", str(exc))
            return
        self.storage_file = path
        self.status.set(f"Exported '{race['name']}' to VISE storage. Close the game before exporting, then hot-reload or relaunch VISE.")
        LOGGER.info("Exported race %s (%s): points=%d stops=%d target=%s", race.get("name"), race.get("id"), len(points), len(stops), path)
        messagebox.showinfo("Race exported", self.status.get())


def main() -> None:
    LOGGER.info("Opening Race Editor")
    parser = argparse.ArgumentParser()
    parser.add_argument("--storage-file", type=Path)
    args = parser.parse_args()
    RaceEditor(args.storage_file).mainloop()


if __name__ == "__main__":
    main()
