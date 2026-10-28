"""Entry point: parse a map, route the drones, and run the simulation.

Usage:
    python3 main.py                 open the GUI map menu
    python3 main.py <map> --gui     open the GUI directly on one map
    python3 main.py <map>           terminal output only
"""
import argparse
import sys
from pathlib import Path

from exceptions import MapParsingError
from filter import GraphFilter
from models import NetworkMap
from parser import MapParser
from simulator import DroneSimulator
from solver import Solver

MAPS_DIR = Path(__file__).parent / "maps"


def _fail(message: str) -> None:
    """Print an error message to stderr and exit with status 1.

    Args:
        message: Human-readable description of what went wrong.
    """
    print(f"Error: {message}", file=sys.stderr)
    sys.exit(1)


def build_simulation(map_path: Path) -> tuple[DroneSimulator, NetworkMap]:
    """Parse a map file, solve the routing, and build a simulator.

    Args:
        map_path: Path to the map file.

    Returns:
        A ready-to-run simulator and the parsed map.

    Raises:
        MapParsingError: If the map file is invalid.
        ValueError: If the map cannot be solved.
        OSError: If the file cannot be read.
        UnicodeDecodeError: If the file is not a text file.
    """
    if not map_path.is_file():
        raise ValueError(f"Map file '{map_path}' not found or is not a file.")
    network_map = MapParser(str(map_path)).parse()

    graph_filter = GraphFilter(network_map)
    if not graph_filter.filter_graph():
        raise ValueError("The start/end zones are blocked or unreachable.")
    if (network_map.start_zone is None
            or network_map.end_zone is None
            or network_map.nb_drones is None):
        raise ValueError("Map is missing start/end zone or drone count.")

    solver = Solver(
        filtered_graph=graph_filter,
        start_zone=network_map.start_zone,
        end_zone=network_map.end_zone,
        total_drones=network_map.nb_drones,
    )
    simulator = DroneSimulator(
        solution_plan=solver.solve(),
        graph=graph_filter,
        end_zone=network_map.end_zone,
    )
    return simulator, network_map


def run_gui(first_map: Path | None) -> None:
    """Open the window, show the map menu and run the chosen maps.

    After a simulation the user can press M to return to the menu.

    Args:
        first_map: Map to open immediately, or None to start in the menu.
    """
    try:
        import pygame
        from menu import MapMenu
        from visualizer import PygameVisualizer
    except ImportError:
        _fail("pygame is not installed (run 'make install').")
        return

    pygame.init()
    screen = pygame.display.set_mode(
        (PygameVisualizer.WIDTH, PygameVisualizer.HEIGHT))
    menu = MapMenu(MAPS_DIR)
    choice = first_map
    try:
        while True:
            if choice is None:
                choice = menu.run(screen)
                if choice is None:
                    break
            print(f"--- {choice.name} ---")
            try:
                simulator, network_map = build_simulation(choice)
            except (MapParsingError, ValueError, OSError,
                    UnicodeDecodeError) as error:
                menu.error = f"{choice.name}: {error}"
                choice = None
                continue
            menu.error = ""
            visualizer = PygameVisualizer(simulator, network_map)
            if not visualizer.run(screen):
                break
            choice = None
    finally:
        pygame.quit()


def main() -> None:
    """Read the command line and start the GUI or the terminal mode."""
    arg_parser = argparse.ArgumentParser(
        description="Drone Traffic Routing Simulation"
    )
    arg_parser.add_argument(
        "map_file", nargs="?", default=None,
        help="Path to the map file (omit it to choose from a menu)",
    )
    arg_parser.add_argument(
        "--gui",
        action="store_true",
        help="Open the graphical visualizer",
    )
    args = arg_parser.parse_args()

    try:
        if args.map_file is None:
            run_gui(None)
        elif args.gui:
            run_gui(Path(args.map_file))
        else:
            simulator, _ = build_simulation(Path(args.map_file))
            simulator.run()
    except MapParsingError as error:
        _fail(str(error))
    except UnicodeDecodeError:
        _fail(f"'{args.map_file}' is not a readable text file.")
    except OSError as error:
        _fail(f"Could not read '{args.map_file}': {error.strerror}")
    except (ValueError, RuntimeError) as error:
        _fail(str(error))
    except KeyboardInterrupt:
        print("\nInterrupted.", file=sys.stderr)
        sys.exit(130)


if __name__ == "__main__":
    main()
