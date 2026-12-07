*This project has been created as part of the 42 curriculum by vde-alme.*

# Description

Fly-in is an object-oriented Python 3 drone-routing simulator. It parses a
map file, builds a custom graph, finds weighted paths, schedules simultaneous
drones, and enforces zone and connection capacities.

# Instructions

Install dependencies:

```sh
make install
```

Run a map:

```sh
make run MAP=official_maps/easy/01_linear_path.txt
```

Or execute directly:

```sh
python3 main.py official_maps/easy/01_linear_path.txt
```

Debug mode:

```sh
make debug MAP=official_maps/easy/01_linear_path.txt
```

Run all official maps:

```sh
make official
```

Run the graphical interface:

```sh
make gui MAP=official_maps/easy/01_linear_path.txt
```

# Resources

- Python 3 documentation: https://docs.python.org/3/
- PEP 257: https://peps.python.org/pep-0257/
- Dijkstra algorithm: https://en.wikipedia.org/wiki/Dijkstra%27s_algorithm
- Graph theory basics: https://en.wikipedia.org/wiki/Graph_(discrete_mathematics)
- flake8: https://flake8.pycqa.org/
- mypy: https://mypy.readthedocs.io/

AI was used to structure the implementation, parser edge cases, tests, and
documentation. The final implementation was reviewed and adapted by the author.

# Algorithm explanation

The parser creates `Zone`, `Connection`, and `MapData` objects. `Dijkstra`
calculates weighted shortest distances over the custom adjacency graph.
Restricted destinations cost two turns; normal and priority destinations cost
one turn. Priority destinations receive route-selection preference.

Each turn uses one state snapshot. Drones may move simultaneously, vacated
zone capacity is available in the same turn, and incoming reservations are
counted before moves are accepted. Restricted movements occupy their
connection and arrive after two turns. Delivered drones leave the simulation.

Dijkstra has O((V + E) log V) time complexity per complete distance search
and O(V + E) memory complexity. The implementation caches the resulting
distance map for the active simulation.

# Visual representation

The terminal prints one movement line per turn. Every movement is formatted
as `D<ID>-<zone>` or `D<ID>-<connection>`.

A Tkinter graphical interface can draw the custom graph, zone colors,
drone positions, turns, playback controls, and capacity usage.

# Example input

```text
# Easy example
nb_drones: 2

start_hub: base 0 0 [color=green]
end_hub: goal 2 0 [color=yellow]
hub: middle 1 0 [zone=normal color=blue]
connection: base-middle
connection: middle-goal
```

Example output:

```text
D1-middle
D1-goal D2-middle
D2-goal
```

# Bonus

The official challenger map is included in
`official_maps/challenger/01_the_impossible_dream.txt`. The attached
challenger benchmark requires `43` turns.

Run it with:

```sh
make bonus
```
