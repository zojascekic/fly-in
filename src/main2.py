import sys
import argparse
from pathlib import Path

from parser import MapParser
from filter import GraphFilter
from solver import Solver
from simulator import DroneSimulator


def main() -> None:
    """Parse the map, solve routing, and run the simulation."""
    arg_parser = argparse.ArgumentParser(
        description="Drone Traffic Routing Simulation"
    )
    arg_parser.add_argument("map_file", type=str, help="Path to the map file")
    arg_parser.add_argument(
        "--gui",
        action="store_true",
        help="Launch graphical visualization instead of text-only output",
    )
    args = arg_parser.parse_args()
    map_path = Path(args.map_file)

    if not map_path.exists():
        print(f"Error: Map file '{map_path}' not found.", file=sys.stderr)
        sys.exit(1)

    try:
        network_map = MapParser(str(map_path)).parse()

        graph_filter = GraphFilter(network_map)
        if not graph_filter.filter_graph():
            print(
                "Error: The map graph is invalid or the start/end zones "
                "are unreachable.",
                file=sys.stderr,
            )
            sys.exit(1)

        if (network_map.start_zone is None
                or network_map.end_zone is None
                or network_map.nb_drones is None):
            raise ValueError("Network map is missing start/end zone")

        solver = Solver(
            filtered_graph=graph_filter,
            start_zone=network_map.start_zone,
            end_zone=network_map.end_zone,
            total_drones=network_map.nb_drones,
        )
        solution_plan = solver.solve()

        simulator = DroneSimulator(
            solution_plan=solution_plan,
            graph=graph_filter,
            end_zone=network_map.end_zone
        )

        if args.gui:
            from visualizer import PygameVisualizer
            PygameVisualizer(simulator, network_map).run()
        else:
            simulator.run()

    except Exception:
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()
