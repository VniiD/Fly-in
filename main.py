import sys
from typing import List, NoReturn

from fly_in import FlyInError, MapParser
from simulation import Simulation


def fail(message: str) -> NoReturn:
    """Print a clear error and exit with status one."""
    sys.stderr.write(f"Error: {message}\n")
    raise SystemExit(1)


def main() -> int:
    """Parse command-line arguments and run the simulation."""
    arguments: List[str] = sys.argv[1:]
    if len(arguments) == 1 and arguments[0] in ("--gui", "-g"):
        try:
            from gui import FlyInGUI

            application = FlyInGUI()
            application.run()
            return 0
        except ImportError as error:
            fail(str(error))
    if len(arguments) == 2 and arguments[0] in ("--gui", "-g"):
        try:
            from gui import FlyInGUI

            application = FlyInGUI(arguments[1])
            application.run()
            return 0
        except ImportError as error:
            fail(str(error))
    if len(arguments) != 1:
        fail("usage: python3 main.py [--gui] [map_file]")
    try:
        map_data = MapParser(arguments[0]).parse()
        turn_count = Simulation(map_data).run()
    except FlyInError as error:
        fail(str(error))
    except RuntimeError as error:
        fail(str(error))
    print(f"# completed in {turn_count} turns")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
