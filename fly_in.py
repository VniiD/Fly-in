from dataclasses import dataclass
from pathlib import Path
import sys
from typing import Dict, Iterable, List, Optional, Set, Tuple


class FlyInError(Exception):
    """Base exception for user-visible Fly-in errors."""


class ParseError(FlyInError):
    """Raised when a map file is syntactically invalid."""


@dataclass(frozen=True)
class Zone:
    """Description of a graph zone."""

    name: str
    x: int
    y: int
    zone_type: str = "normal"
    color: str = "none"
    max_drones: int = 1


@dataclass(frozen=True)
class Connection:
    """Description of a bidirectional connection."""

    name: str
    left: str
    right: str
    max_capacity: int = 1


class MapParser:
    """Parse and validate a Fly-in map file."""

    VALID_TYPES: Set[str] = {"normal", "blocked", "restricted", "priority"}

    def __init__(self, path: str) -> None:
        """Initialize the parser with a map path."""
        self.path: str = path

    def parse(self) -> "MapData":
        """Read and validate the complete map."""
        zones: Dict[str, Zone] = {}
        connections: Dict[str, Connection] = {}
        drone_count: Optional[int] = None
        start: Optional[str] = None
        end: Optional[str] = None

        try:
            lines: List[str] = Path(self.path).read_text(
                encoding="utf-8"
            ).splitlines()
        except OSError as error:
            raise ParseError(
                f"Could not read '{self.path}': {error}"
            ) from error

        if not lines:
            raise ParseError("missing required line: nb_drones")
        first_content: int = 1
        for index, text in enumerate(lines):
            stripped: str = text.strip()
            if stripped and not stripped.startswith("#"):
                first_content = index + 1
                if not stripped.startswith("nb_drones:"):
                    raise ParseError(
                        f"line {first_content}: the first content "
                        "line must define nb_drones"
                    )
                break

        for line_number, original in enumerate(lines, start=1):
            line: str = original.strip()
            if not line or line.startswith("#"):
                continue
            try:
                if line.startswith("nb_drones:"):
                    if line_number != first_content:
                        raise ParseError(
                            f"line {line_number}: nb_drones must be "
                            "the first line"
                        )
                    drone_count = self._parse_drone_count(line)
                elif line.startswith("start_hub:"):
                    zone, zones = self._parse_zone(
                        line, "start_hub:", line_number, zones
                    )
                    if start is not None:
                        raise ParseError(
                            f"line {line_number}: exactly one "
                            "start_hub is allowed"
                        )
                    start = zone.name
                    zones[zone.name] = zone
                elif line.startswith("end_hub:"):
                    zone, zones = self._parse_zone(
                        line, "end_hub:", line_number, zones
                    )
                    if end is not None:
                        raise ParseError(
                            f"line {line_number}: exactly one "
                            "end_hub is allowed"
                        )
                    end = zone.name
                    zones[zone.name] = zone
                elif line.startswith("hub:"):
                    zone, zones = self._parse_zone(
                        line, "hub:", line_number, zones
                    )
                    zones[zone.name] = zone
                elif line.startswith("connection:"):
                    connection: Connection = self._parse_connection(
                        line, line_number, set(zones)
                    )
                    if connection.name in connections:
                        raise ParseError(
                            f"line {line_number}: duplicate connection "
                            f"'{connection.name}'"
                        )
                    for existing in connections.values():
                        if self._same_connection(existing, connection):
                            raise ParseError(
                                f"line {line_number}: duplicate connection "
                                f"'{existing.name}'"
                            )
                    connections[connection.name] = connection
                else:
                    raise ParseError(
                        f"line {line_number}: unknown statement"
                    )
            except ParseError as error:
                raise error

        if drone_count is None:
            raise ParseError("missing required line: nb_drones")
        if start is None:
            raise ParseError("missing exactly one start_hub")
        if end is None:
            raise ParseError("missing exactly one end_hub")

        return MapData(drone_count, zones, connections, start, end)

    def _parse_drone_count(self, line: str) -> int:
        """Parse and validate the nb_drones value."""
        text: str = line.split(":", 1)[1].strip()
        if not text or not text.isdigit():
            raise ParseError("nb_drones must be a positive integer")
        value: int = int(text)
        if value <= 0:
            raise ParseError("nb_drones must be a positive integer")
        return value

    def _parse_zone(
        self,
        line: str,
        prefix: str,
        line_number: int,
        zones: Dict[str, Zone],
    ) -> Tuple[Zone, Dict[str, Zone]]:
        """Parse a start, end, or regular zone line."""
        body: str = line[len(prefix):].strip()
        metadata_start: int = body.find("[")
        if metadata_start >= 0:
            body_name: str = body[:metadata_start].strip()
            metadata_text: str = body[metadata_start:]
            metadata: Dict[str, str] = self._parse_metadata(
                metadata_text, line_number
            )
        else:
            body_name = body
            metadata = {}
        zone_metadata_keys: Set[str] = {
            "zone",
            "color",
            "max_drones",
        }
        if any(key not in zone_metadata_keys for key in metadata):
            raise ParseError(
                f"line {line_number}: invalid metadata for zone"
            )

        parts: List[str] = body_name.split()
        if len(parts) != 3:
            raise ParseError(
                f"line {line_number}: zone expects name x y"
            )
        name: str = parts[0]
        if "-" in name or " " in name:
            raise ParseError(
                f"line {line_number}: zone name cannot contain '-' or spaces"
            )
        if name in zones:
            raise ParseError(
                f"line {line_number}: duplicate zone '{name}'"
            )
        try:
            x: int = int(parts[1])
            y: int = int(parts[2])
        except ValueError as error:
            raise ParseError(
                f"line {line_number}: zone coordinates must be integers"
            ) from error

        zone_type: str = metadata.get("zone", "normal")
        if zone_type not in self.VALID_TYPES:
            raise ParseError(
                f"line {line_number}: invalid zone type '{zone_type}'"
            )
        color: str = metadata.get("color", "none")
        if not color or any(character.isspace() for character in color):
            raise ParseError(
                f"line {line_number}: color must be a single word"
            )
        if prefix in ("start_hub:", "end_hub:"):
            max_drones = 1
        else:
            text_capacity: str = metadata.get("max_drones", "1")
            if not text_capacity.isdigit():
                raise ParseError(
                    f"line {line_number}: "
                    "max_drones must be a positive integer"
                )
            max_drones = int(text_capacity)
            if max_drones <= 0:
                raise ParseError(
                    f"line {line_number}: "
                    "max_drones must be a positive integer"
                )
        zone: Zone = Zone(name, x, y, zone_type, color, max_drones)
        return zone, zones

    def _parse_connection(
        self,
        line: str,
        line_number: int,
        known_zones: Set[str],
    ) -> Connection:
        """Parse a connection and validate both endpoints."""
        body: str = line[len("connection:"):].strip()
        metadata_start: int = body.find("[")
        if metadata_start >= 0:
            route: str = body[:metadata_start].strip()
            metadata: Dict[str, str] = self._parse_metadata(
                body[metadata_start:], line_number
            )
        else:
            route = body
            metadata = {}
        if any(
            key not in {"max_link_capacity"}
            for key in metadata
        ):
            raise ParseError(
                f"line {line_number}: invalid metadata for connection"
            )
        if "-" not in route:
            raise ParseError(
                f"line {line_number}: invalid connection syntax"
            )
        route_parts: List[str] = route.split("-")
        if len(route_parts) != 2:
            raise ParseError(
                f"line {line_number}: connection syntax forbids "
                "dash zone names"
            )
        left: str = route_parts[0].strip()
        right: str = route_parts[1].strip()
        if not left or not right:
            raise ParseError(
                f"line {line_number}: invalid connection endpoints"
            )
        if left not in known_zones or right not in known_zones:
            raise ParseError(
                f"line {line_number}: connection uses an undefined zone"
            )
        try:
            capacity: int = int(metadata.get("max_link_capacity", "1"))
        except ValueError as error:
            raise ParseError(
                f"line {line_number}: max_link_capacity must be positive"
            ) from error
        if capacity <= 0:
            raise ParseError(
                f"line {line_number}: max_link_capacity must be positive"
            )
        name: str = f"{left}-{right}"
        return Connection(name, left, right, capacity)

    def _parse_metadata(
        self,
        text: str,
        line_number: int,
    ) -> Dict[str, str]:
        """Parse bracketed key=value metadata."""
        text = text.strip()
        if not (text.startswith("[") and text.endswith("]")):
            raise ParseError(
                f"line {line_number}: metadata block is not closed"
            )
        inner: str = text[1:-1].strip()
        if not inner:
            return {}
        result: Dict[str, str] = {}
        for item in inner.split():
            if "=" not in item:
                raise ParseError(
                    f"line {line_number}: invalid metadata '{item}'"
                )
            key, value = item.split("=", 1)
            if not key or not value:
                raise ParseError(
                    f"line {line_number}: invalid metadata '{item}'"
                )
            if key in result:
                raise ParseError(
                    f"line {line_number}: duplicate metadata '{key}'"
                )
            result[key] = value
        allowed: Set[str] = {
            "zone",
            "color",
            "max_drones",
            "max_link_capacity",
        }
        if any(key not in allowed for key in result):
            raise ParseError(
                f"line {line_number}: unknown metadata key"
            )
        return result

    def _same_connection(
        self,
        first: Connection,
        second: Connection,
    ) -> bool:
        """Test whether two connections are the same undirected edge."""
        return (
            {first.left, first.right} == {second.left, second.right}
        )


class MapData:
    """Store parsed zones and connections."""

    def __init__(
        self,
        drone_count: int,
        zones: Dict[str, Zone],
        connections: Dict[str, Connection],
        start: str,
        end: str,
    ) -> None:
        """Initialize immutable map information for simulation use."""
        self.drone_count: int = drone_count
        self.zones: Dict[str, Zone] = zones
        self.connections: Dict[str, Connection] = connections
        self.start: str = start
        self.end: str = end

    def neighbors(self, zone_name: str) -> List[str]:
        """Return all adjacent zone names."""
        neighbors: List[str] = []
        for connection in self.connections.values():
            if connection.left == zone_name:
                neighbors.append(connection.right)
            elif connection.right == zone_name:
                neighbors.append(connection.left)
        return neighbors

    def connection_between(
        self,
        left: str,
        right: str,
    ) -> Optional[Connection]:
        """Return the connection joining two zones."""
        for connection in self.connections.values():
            if (
                connection.left == left
                and connection.right == right
            ) or (
                connection.left == right
                and connection.right == left
            ):
                return connection
        return None


class Drone:
    """Track one drone's position or in-transit state."""

    def __init__(self, identifier: int, start: str) -> None:
        """Initialize a drone at the start zone."""
        self.identifier: int = identifier
        self.zone: Optional[str] = start
        self.destination: Optional[str] = None
        self.connection_name: Optional[str] = None
        self.arrival_turn: Optional[int] = None
        self.delivered: bool = False


class TerminalView:
    """Render movement and zone colors in the terminal."""

    ANSI_COLORS: Dict[str, str] = {
        "black": "\033[30m",
        "red": "\033[31m",
        "green": "\033[32m",
        "yellow": "\033[33m",
        "blue": "\033[34m",
        "magenta": "\033[31m",
        "cyan": "\033[36m",
        "white": "\033[37m",
        "gray": "\033[90m",
        "grey": "\033[90m",
    }

    def print_turn(
        self,
        turn: int,
        movements: Iterable[str],
        colors: Dict[str, str],
    ) -> None:
        """Print one movement line with optional ANSI color."""
        movement_list: List[str] = list(movement for movement in movements)
        if not movement_list:
            return
        sys.stdout.write(f"{' '.join(movement_list)}\n")

    def print_legend(self, zones: Iterable[Zone]) -> None:
        """Print a colored zone legend to stderr."""
        entries: List[str] = []
        reset: str = "\033[0m"
        for zone in zones:
            color: str = self.ANSI_COLORS.get(zone.color, "")
            entries.append(f"{color}{zone.name}{reset}")
        if entries:
            sys.stderr.write("Zones: " + " ".join(entries) + "\n")
