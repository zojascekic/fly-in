import sys
import argparse
from pathlib import Path

# Adjust these import paths to match your actual folder structure
from parser import MapParser
from filter import GraphFilter
from solver import Solver
from simulator import DroneSimulator


def main():
    # 1. Set up command line argument parsing
    parser = argparse.ArgumentParser(description="Drone Traffic Routing Simulation")
    parser.add_argument("map_file", type=str, help="Path to the map text file")
    parser.add_argument(
        "--gui",
        action="store_true",
        help="Launch graphical visualization instead of text-only output"
    )

    args = parser.parse_args()
    map_path = Path(args.map_file)

    if not map_path.exists():
        print(f"Error: Map file '{map_path}' not found.", file=sys.stderr)
        sys.exit(1)

    try:
        # 2. Parse the raw map file
        print(f"Parsing map: {map_path.name}...")
        map_parser = MapParser(str(map_path))
        network_map = map_parser.parse()

        # 3. Filter and sanitize the graph
        graph_filter = GraphFilter(network_map)
        is_solvable = graph_filter.filter_graph()

        if not is_solvable:
            print("Error: The map graph is invalid or the start/end zones" \
                  "are unreachable.", file=sys.stderr)
            sys.exit(1)

        # 4. Run the Solver to calculate optimal paths and drone allocations
        print("Running pathfinding solver...")
        if (network_map.start_zone is None or
                network_map.end_zone is None or network_map.nb_drones is None):
            raise ValueError("Network map is missing valid start or end zone")
        print("DEBUG total_drones from map:", network_map.nb_drones)
        solver = Solver(
            filtered_graph=graph_filter,
            start_zone=network_map.start_zone,
            end_zone=network_map.end_zone,
            total_drones=network_map.nb_drones
        )
        solution_plan = solver.solve()
        print("DEBUG - Solution Plan:", solution_plan)

        # 5. Initialize the Simulation Engine
        print("Initializing simulation engine...")
        simulator = DroneSimulator(
            solution_plan=solution_plan,
            graph=graph_filter
        )

        # 6. Output Handling (CLI vs GUI)
        if args.gui:
            print("Launching graphical user interface...")
            # visualizer = PygameVisualizer(simulator)
            # visualizer.run()
            print("GUI mode placeholder: Connect your visualizer class here.")
        else:
            print("\n--- Simulation Output Log ---")
            simulator.run()

    except Exception as e:
        print(f"Execution Error: {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
