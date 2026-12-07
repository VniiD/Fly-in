"""Tests for Fly-in official and edge-case maps."""

from pathlib import Path
from tempfile import TemporaryDirectory

import pytest

from fly_in import MapParser, ParseError
from simulation import Simulation


@pytest.mark.parametrize(
    ("relative_path", "drone_count"),
    [
        ("easy/01_linear_path.txt", 2),
        ("easy/02_simple_fork.txt", 4),
        ("easy/03_basic_capacity.txt", 4),
        ("medium/01_dead_end_trap.txt", 5),
        ("medium/02_circular_loop.txt", 6),
        ("medium/03_priority_puzzle.txt", 5),
        ("hard/01_maze_nightmare.txt", 8),
        ("hard/02_capacity_hell.txt", 12),
        ("hard/03_ultimate_challenge.txt", 15),
    ],
)
def test_official_maps_deliver_all(
    relative_path: str,
    drone_count: int,
) -> None:
    """Every attached official map must deliver every drone."""
    map_path: Path = (
        Path(__file__).parent
        / "official_maps"
        / relative_path
    )
    map_data = MapParser(str(map_path)).parse()
    assert map_data.drone_count == drone_count
    assert Simulation(map_data).run() > 0


def test_official_circular_loop_is_optimal() -> None:
    """Official circular loop completes in the benchmark's 10 turns."""
    map_path: Path = (
        Path(__file__).parent
        / "official_maps"
        / "medium"
        / "02_circular_loop.txt"
    )
    map_data = MapParser(str(map_path)).parse()
    assert Simulation(map_data).run() == 10


def test_official_challenger_delivers_all() -> None:
    """The attached challenger map must complete."""
    map_path: Path = (
        Path(__file__).parent
        / "official_maps"
        / "challenger"
        / "01_the_impossible_dream.txt"
    )
    map_data = MapParser(str(map_path)).parse()
    assert map_data.drone_count == 25
    turns: int = Simulation(map_data).run()
    assert turns == 43


def test_duplicate_zone_is_rejected() -> None:
    """The parser rejects duplicate zone names."""
    with TemporaryDirectory() as directory:
        path: Path = Path(directory) / "duplicate.txt"
        path.write_text(
            "nb_drones: 1\n"
            "start_hub: base 0 0\n"
            "end_hub: goal 1 0\n"
            "hub: base 2 0\n",
            encoding="utf-8",
        )
        with pytest.raises(ParseError):
            MapParser(str(path)).parse()


def test_duplicate_connection_is_rejected() -> None:
    """The parser rejects bidirectional duplicate connections."""
    with TemporaryDirectory() as directory:
        path: Path = Path(directory) / "duplicate.txt"
        path.write_text(
            "nb_drones: 1\n"
            "start_hub: base 0 0\n"
            "end_hub: goal 2 0\n"
            "hub: middle 1 0\n"
            "connection: base-middle\n"
            "connection: middle-base\n",
            encoding="utf-8",
        )
        with pytest.raises(ParseError):
            MapParser(str(path)).parse()


def test_invalid_zone_type_is_rejected() -> None:
    """Unknown zone types produce a parser error."""
    with TemporaryDirectory() as directory:
        path: Path = Path(directory) / "invalid.txt"
        path.write_text(
            "nb_drones: 1\n"
            "start_hub: base 0 0\n"
            "end_hub: goal 1 0\n"
            "hub: wall 1 0 [zone=unknown]\n",
            encoding="utf-8",
        )
        with pytest.raises(ParseError):
            MapParser(str(path)).parse()


def test_disconnected_map_is_rejected_by_simulation() -> None:
    """Disconnected graphs fail clearly."""
    with TemporaryDirectory() as directory:
        path: Path = Path(directory) / "disconnected.txt"
        path.write_text(
            "nb_drones: 1\n"
            "start_hub: base 0 0\n"
            "end_hub: goal 10 10\n"
            "hub: isolated 1 1\n"
            "connection: base-isolated\n",
            encoding="utf-8",
        )
        map_data = MapParser(str(path)).parse()
        with pytest.raises(RuntimeError):
            Simulation(map_data).run()
