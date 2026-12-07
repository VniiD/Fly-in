"""Tkinter graphical interface for the Fly-in simulation."""

import tkinter as tk
from tkinter import filedialog, messagebox
from pathlib import Path
from typing import Dict, Optional

from fly_in import MapData, MapParser, ParseError, Zone
from simulation import Simulation


class FlyInGUI:
    """Object-oriented graphical controller for a Fly-in map."""

    TK_COLORS: Dict[str, str] = {
        "black": "#000000",
        "red": "#c0392b",
        "green": "#27ae60",
        "yellow": "#f1c40f",
        "blue": "#2980b9",
        "magenta": "#8e44ad",
        "cyan": "#16a085",
        "white": "#ecf0f1",
        "gray": "#7f8c8d",
        "grey": "#7f8c8d",
    }

    def __init__(self, map_path: Optional[str] = None) -> None:
        """Initialize the window and optionally load a map."""
        self.root: tk.Tk = tk.Tk()
        self.root.title("Fly-in Drone Routing")
        self.root.geometry("900x650")
        self.canvas: tk.Canvas = tk.Canvas(
            self.root,
            bg="#f8f9fa",
            highlightthickness=0,
        )
        self.canvas.pack(fill=tk.BOTH, expand=True)
        drone_path: Path = Path(__file__).parent / "assets" / "drone.png"
        self.drone_image: tk.PhotoImage = tk.PhotoImage(
            file=str(drone_path)
        ).subsample(16, 16)
        self.status: tk.StringVar = tk.StringVar(
            value="Open a map to begin"
        )
        status_bar: tk.Label = tk.Label(
            self.root,
            textvariable=self.status,
            anchor="w",
        )
        status_bar.pack(fill=tk.X)
        controls: tk.Frame = tk.Frame(self.root)
        controls.pack(fill=tk.X)
        tk.Button(
            controls,
            text="Open Map",
            command=self.open_map,
        ).pack(side=tk.LEFT)
        tk.Button(
            controls,
            text="Step",
            command=self.step,
        ).pack(side=tk.LEFT)
        tk.Button(
            controls,
            text="Play",
            command=self.play,
        ).pack(side=tk.LEFT)
        tk.Button(
            controls,
            text="Pause",
            command=self.pause,
        ).pack(side=tk.LEFT)
        tk.Button(
            controls,
            text="Reset",
            command=self.reset,
        ).pack(side=tk.LEFT)
        self.capacity_label: tk.StringVar = tk.StringVar(
            value="Capacity: select a turn"
        )
        tk.Label(
            controls,
            textvariable=self.capacity_label,
        ).pack(side=tk.LEFT)
        self.speed: tk.Scale = tk.Scale(
            controls,
            from_=1,
            to=100,
            orient=tk.HORIZONTAL,
            label="Turns/second",
        )
        self.speed.set(10)
        self.speed.pack(side=tk.RIGHT)
        self.map_data: Optional[MapData] = None
        self.simulation: Optional[Simulation] = None
        self.playing: bool = False
        self.job: Optional[str] = None
        self.map_path: Optional[str] = map_path
        if map_path is not None:
            self.load_map(map_path)

    def run(self) -> None:
        """Start the Tkinter event loop."""
        self.root.mainloop()

    def open_map(self) -> None:
        """Open a map selected by the user."""
        path: Optional[str] = filedialog.askopenfilename(
            title="Select a Fly-in map",
            filetypes=[("Fly-in maps", "*.txt"), ("All files", "*.*")],
        )
        if path:
            self.load_map(path)

    def load_map(self, path: str) -> None:
        """Parse and draw a map, resetting simulation state."""
        try:
            map_data: MapData = MapParser(path).parse()
        except (ParseError, OSError) as error:
            messagebox.showerror("Invalid map", str(error))
            return
        self.pause()
        self.map_path = path
        self.map_data = map_data
        self.reset()

    def reset(self) -> None:
        """Reset the active simulation to turn zero."""
        if self.map_data is None:
            return
        self.pause()
        self.simulation = Simulation(self.map_data)
        self.status.set(
            f"Turn 0 - {self.map_data.drone_count} drones"
        )
        self.draw()

    def step(self) -> None:
        """Advance the simulation by exactly one turn."""
        if self.simulation is None or self.map_data is None:
            messagebox.showinfo("No map", "Open a map first.")
            return
        if all(drone.delivered for drone in self.simulation.drones):
            self.status.set(
                f"Completed in {self.simulation.turn} turns"
            )
            return
        self.simulation.turn += 1
        try:
            movements = self.simulation._run_turn()
        except RuntimeError as error:
            messagebox.showerror("Simulation error", str(error))
            self.pause()
            return
        del movements
        delivered: int = sum(
            1
            for drone in self.simulation.drones
            if drone.delivered
        )
        self.status.set(
            f"Turn {self.simulation.turn} - "
            f"{delivered}/{self.map_data.drone_count} delivered"
        )
        self.draw()

    def play(self) -> None:
        """Schedule continuous turns until all drones are delivered."""
        if self.simulation is None:
            messagebox.showinfo("No map", "Open a map first.")
            return
        if self.playing:
            return
        self.playing = True
        self.schedule_step()

    def schedule_step(self) -> None:
        """Schedule the next GUI turn."""
        if not self.playing:
            return
        self.step()
        if self.simulation is None:
            self.pause()
            return
        if all(drone.delivered for drone in self.simulation.drones):
            self.pause()
            return
        speed: int = int(self.speed.get())
        delay: int = max(10, 1000 // max(1, speed))
        self.job = self.root.after(delay, self.schedule_step)

    def pause(self) -> None:
        """Stop scheduled playback."""
        self.playing = False
        if self.job is not None:
            self.root.after_cancel(self.job)
            self.job = None

    def draw(self) -> None:
        """Draw connections, zones and all drone positions."""
        self.canvas.delete("all")
        if self.map_data is None or self.simulation is None:
            return
        self.update_capacity_label()
        positions: Dict[str, tuple[int, int]] = self._zone_positions()
        for connection in self.map_data.connections.values():
            left: Optional[tuple[int, int]] = positions.get(
                connection.left
            )
            right: Optional[tuple[int, int]] = positions.get(
                connection.right
            )
            if left is not None and right is not None:
                self.canvas.create_line(
                    left[0],
                    left[1],
                    right[0],
                    right[1],
                    fill="#34495e",
                    width=3,
                )
        for name, zone in self.map_data.zones.items():
            position: Optional[tuple[int, int]] = positions.get(name)
            if position is None:
                continue
            x_coordinate, y_coordinate = position
            color: str = self.zone_color(zone)
            outline: str = "#e74c3c"
            if zone.zone_type == "blocked":
                outline = "#7f8c8d"
            elif zone.zone_type == "priority":
                outline = "#27ae60"
            elif zone.zone_type == "restricted":
                outline = "#f39c12"
            else:
                outline = "#2980b9"
            self.canvas.create_oval(
                x_coordinate - 24,
                y_coordinate - 24,
                x_coordinate + 24,
                y_coordinate + 24,
                fill=color,
                outline=outline,
                width=3,
            )
            self.canvas.create_text(
                x_coordinate,
                y_coordinate,
                text=name,
                fill="#2c3e50",
            )
        for drone in self.simulation.drones:
            drone_position: Optional[tuple[int, int]] = None
            if drone.delivered:
                drone_position = positions.get(self.map_data.end)
            elif drone.destination is not None:
                drone_position = positions.get(drone.destination)
            elif drone.zone is not None:
                drone_position = positions.get(drone.zone)
            if drone_position is None:
                continue
            x_coordinate, y_coordinate = drone_position
            offset: int = (drone.identifier % 5) * 8
            self.canvas.create_image(
                x_coordinate + offset,
                y_coordinate - offset,
                image=self.drone_image,
            )

    def update_capacity_label(self) -> None:
        """Display usage for one zone and one connection."""
        if self.map_data is None or self.simulation is None:
            return
        simulation = self.simulation
        zone_name: str = max(
            self.map_data.zones,
            key=lambda name: sum(
                1
                for drone in simulation.drones
                if drone.zone == name or drone.destination == name
            ),
        )
        zone_usage: int = sum(
            1
            for drone in self.simulation.drones
            if drone.zone == zone_name
            or drone.destination == zone_name
        )
        if zone_name in (self.map_data.start, self.map_data.end):
            zone_capacity_text: str = "unlimited"
        else:
            zone_capacity_text = str(
                self.map_data.zones[zone_name].max_drones
            )
        connection_name: str = ""
        connection_usage: int = 0
        connection_capacity: int = 0
        for connection in self.map_data.connections.values():
            connection_name = connection.name
            connection_usage = self.simulation.transit_usage.get(
                connection.name,
                0,
            )
            connection_capacity = connection.max_capacity
            break
        if connection_name:
            self.capacity_label.set(
                f"Zone {zone_name}: {zone_usage}/"
                f"{zone_capacity_text} drones, "
                f"Connection {connection_name}: "
                f"{connection_usage}/{connection_capacity} used"
            )
        else:
            self.capacity_label.set(
                f"Zone {zone_name}: "
                f"{zone_usage}/{zone_capacity_text} drones"
            )

    def _zone_positions(self) -> Dict[str, tuple[int, int]]:
        """Calculate scaled Canvas positions from zone coordinates."""
        if self.map_data is None:
            return {}
        zones: Dict[str, Zone] = self.map_data.zones
        x_values: list[int] = [zone.x for zone in zones.values()]
        y_values: list[int] = [zone.y for zone in zones.values()]
        x_min: int = min(x_values)
        x_max: int = max(x_values)
        y_min: int = min(y_values)
        y_max: int = max(y_values)
        x_range: int = max(1, x_max - x_min)
        y_range: int = max(1, y_max - y_min)
        width: int = max(1, self.canvas.winfo_width())
        height: int = max(1, self.canvas.winfo_height())
        positions: Dict[str, tuple[int, int]] = {}
        for name, zone in zones.items():
            x_coordinate: int = 70 + int(
                (zone.x - x_min) * (width - 140) / x_range
            )
            y_coordinate: int = 70 + int(
                (zone.y - y_min) * (height - 140) / y_range
            )
            positions[name] = (x_coordinate, y_coordinate)
        return positions

    def zone_color(self, zone: Zone) -> str:
        """Return a Canvas color for a zone."""
        if zone.zone_type == "blocked":
            return "#95a5a6"
        if zone.zone_type == "restricted":
            return "#f39c12"
        if zone.zone_type == "priority":
            return "#d5f5e3"
        if zone.color in self.TK_COLORS:
            return self.TK_COLORS[zone.color]
        return "#ffffff"
