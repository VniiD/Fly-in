import heapq
from typing import Dict, List, Optional, Set, Tuple

from fly_in import Connection, Drone, MapData, TerminalView


class Dijkstra:
    """Object-oriented shortest-path calculator."""

    def __init__(self, map_data: MapData) -> None:
        """Initialize the path calculator for a map."""
        self.map_data: MapData = map_data

    def distances(self, start: str) -> Dict[str, int]:
        """Calculate weighted distances from start to every zone."""
        distances: Dict[str, int] = {start: 0}
        queue: List[Tuple[int, str]] = [(0, start)]
        while queue:
            distance, zone_name = heapq.heappop(queue)
            if distance != distances.get(zone_name):
                continue
            for neighbor in self.map_data.neighbors(zone_name):
                zone = self.map_data.zones[neighbor]
                if zone.zone_type == "blocked":
                    continue
                edge_cost: int = 2 if zone.zone_type == "restricted" else 1
                new_distance: int = distance + edge_cost
                if new_distance < distances.get(neighbor, 1_000_000):
                    distances[neighbor] = new_distance
                    heapq.heappush(queue, (new_distance, neighbor))
        return distances


class Simulation:
    """Schedule and execute one complete drone simulation."""

    def __init__(self, map_data: MapData) -> None:
        """Initialize simulation state."""
        self.map_data: MapData = map_data
        self.drones: List[Drone] = [
            Drone(identifier, map_data.start)
            for identifier in range(1, map_data.drone_count + 1)
        ]
        self.transit_usage: Dict[str, int] = {}
        self.view: TerminalView = TerminalView()
        self.turn: int = 0

    def run(self) -> int:
        """Run until every drone reaches the end and return total turns."""
        self.view.print_legend(self.map_data.zones.values())
        while not all(drone.delivered for drone in self.drones):
            self.turn += 1
            if self.turn > 100000:
                raise RuntimeError(
                    "simulation exceeded 100000 turns; likely deadlocked"
                )
            movements: List[str] = self._run_turn()
            if movements:
                colors: Dict[str, str] = {
                    name: zone.color
                    for name, zone in self.map_data.zones.items()
                }
                self.view.print_turn(self.turn, movements, colors)
            elif not any(
                drone.destination is not None
                for drone in self.drones
            ):
                raise RuntimeError(
                    "map is unsolvable: no path can reach the end_hub"
                )
        return self.turn

    def _run_turn(self) -> List[str]:
        """Resolve one simultaneous turn."""
        movements: List[str] = []
        arrived_drones: Set[int] = set()

        for drone in self.drones:
            if drone.delivered:
                continue
            if drone.destination is not None:
                destination: str = drone.destination
                drone.destination = None
                drone.zone = destination
                if drone.connection_name is not None:
                    connection_name: str = drone.connection_name
                    drone.connection_name = None
                    remaining: int = (
                        self.transit_usage.get(connection_name, 0) - 1
                    )
                    if remaining > 0:
                        self.transit_usage[connection_name] = remaining
                    else:
                        self.transit_usage.pop(connection_name, None)
                if destination == self.map_data.end:
                    drone.delivered = True
                else:
                    arrived_drones.add(drone.identifier)
                movements.append(
                    f"D{drone.identifier}-{destination}"
                )

        occupants: Dict[str, int] = self._occupants_without_outgoing()
        outgoing: Dict[str, int] = {}
        incoming: Dict[str, int] = {}
        edge_usage: Dict[str, int] = {}

        for drone in self.drones:
            if drone.delivered or drone.destination is not None:
                continue
            if drone.identifier in arrived_drones:
                continue
            if drone.zone is None:
                continue
            if drone.zone == self.map_data.end:
                drone.delivered = True
                continue

            candidates: List[str] = self._candidate_neighbors(
                drone.zone,
            )
            for candidate in candidates:
                if self._can_move(
                    drone,
                    drone.zone,
                    candidate,
                    occupants,
                    incoming,
                    outgoing,
                    edge_usage,
                ):
                    connection: Optional[Connection] = (
                        self.map_data.connection_between(
                            drone.zone,
                            candidate,
                        )
                    )
                    if connection is None:
                        continue
                    outgoing[drone.zone] = outgoing.get(drone.zone, 0) + 1
                    incoming[candidate] = incoming.get(candidate, 0) + 1
                    zone = self.map_data.zones[candidate]
                    edge_usage[connection.name] = (
                        edge_usage.get(connection.name, 0) + 1
                    )
                    if zone.zone_type == "restricted":
                        drone.zone = None
                        drone.destination = candidate
                        drone.connection_name = connection.name
                        movements.append(
                            f"D{drone.identifier}-{connection.name}"
                        )
                        self.transit_usage[connection.name] = (
                            self.transit_usage.get(connection.name, 0) + 1
                        )
                    else:
                        drone.zone = candidate
                        movements.append(
                            f"D{drone.identifier}-{candidate}"
                        )
                        if candidate == self.map_data.end:
                            drone.delivered = True
                    break

        return movements

    def _occupants_without_outgoing(self) -> Dict[str, int]:
        """Count delivered and in-zone drones at turn start."""
        occupants: Dict[str, int] = {}
        for drone in self.drones:
            if drone.delivered:
                continue
            if drone.zone is not None:
                occupants[drone.zone] = occupants.get(drone.zone, 0) + 1
        return occupants

    def _candidate_neighbors(
        self,
        zone_name: str,
    ) -> List[str]:
        """Return neighbors ordered by weighted route quality."""
        candidates: List[str] = []
        dijkstra: Dijkstra = Dijkstra(self.map_data)
        from_origin: Dict[str, int] = dijkstra.distances(zone_name)
        base_distance: Optional[int] = from_origin.get(
            self.map_data.end
        )
        if base_distance is None:
            return candidates
        for neighbor in self.map_data.neighbors(zone_name):
            zone = self.map_data.zones[neighbor]
            if zone.zone_type == "blocked":
                continue
            from_neighbor: Dict[str, int] = dijkstra.distances(neighbor)
            neighbor_distance: Optional[int] = from_neighbor.get(
                self.map_data.end
            )
            if neighbor_distance is None:
                continue
            movement_cost: int = (
                2 if zone.zone_type == "restricted" else 1
            )
            if neighbor_distance + movement_cost == base_distance:
                candidates.append(neighbor)
        candidates.sort(
            key=lambda name: (
                0 if self.map_data.zones[name].zone_type == "priority"
                else 1,
                name,
            )
        )
        return candidates

    def _can_move(
        self,
        drone: Drone,
        origin: str,
        destination: str,
        occupants: Dict[str, int],
        incoming: Dict[str, int],
        outgoing: Dict[str, int],
        edge_usage: Dict[str, int],
    ) -> bool:
        """Check zone and connection capacity at the start of the turn."""
        del drone
        destination_zone = self.map_data.zones[destination]
        if destination_zone.zone_type == "blocked":
            return False
        if destination_zone.zone_type == "restricted":
            reserved: int = incoming.get(destination, 0)
            if reserved >= destination_zone.max_drones:
                return False
        elif destination == self.map_data.end:
            zone_capacity = 1_000_000
        elif destination == self.map_data.start:
            zone_capacity = 1_000_000
        else:
            zone_capacity = destination_zone.max_drones
        if destination_zone.zone_type != "restricted":
            existing: int = occupants.get(destination, 0)
            existing -= outgoing.get(destination, 0)
            reserved = incoming.get(destination, 0)
            if existing + reserved >= zone_capacity:
                return False

        connection: Optional[Connection] = (
            self.map_data.connection_between(origin, destination)
        )
        if connection is None:
            return False
        in_transit: int = self.transit_usage.get(connection.name, 0)
        reserved_on_edge: int = edge_usage.get(connection.name, 0)
        if in_transit + reserved_on_edge >= connection.max_capacity:
            return False
        return True
