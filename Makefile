.PHONY: install run gui bonus official debug clean lint lint-strict

MAP ?= official_maps/easy/01_linear_path.txt

install:
	python3 install_deps.py

run:
	python3 main.py $(MAP)

gui:
	python3 main.py --gui $(MAP)

bonus:
	python3 main.py official_maps/challenger/01_the_impossible_dream.txt

official:
	@python3 main.py official_maps/easy/01_linear_path.txt
	@python3 main.py official_maps/easy/02_simple_fork.txt
	@python3 main.py official_maps/easy/03_basic_capacity.txt
	@python3 main.py official_maps/medium/01_dead_end_trap.txt
	@python3 main.py official_maps/medium/02_circular_loop.txt
	@python3 main.py official_maps/medium/03_priority_puzzle.txt
	@python3 main.py official_maps/hard/01_maze_nightmare.txt
	@python3 main.py official_maps/hard/02_capacity_hell.txt
	@python3 main.py official_maps/hard/03_ultimate_challenge.txt
	@python3 main.py official_maps/challenger/01_the_impossible_dream.txt


debug:
	python3 -m pdb main.py $(MAP)

clean:
	rm -rf __pycache__ .mypy_cache .pytest_cache
	find . -type d -name "__pycache__" -exec rm -rf {} +

lint:
	python3 -m flake8 .
	python3 -m mypy . --warn-return-any --warn-unused-ignores --ignore-missing-imports --disallow-untyped-defs --check-untyped-defs

lint-strict:
	python3 -m flake8 .
	python3 -m mypy . --strict
