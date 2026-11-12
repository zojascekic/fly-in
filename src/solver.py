from filter import GraphFilter
from models import ZoneType, Path
import heapq


class Solver:
    """A macro-level pathfinder and fleet distributor for a drone
    logistics system.

    Attributes:
        graph: The filtered map graph containing capacities.
        start_zone: The starting zone identifier for the drones.
        end_zone: The destination zone identifier for the drones.
        total_drones: The total size of the drone fleet available
            for routing.
    """
    def __init__(
            self,
            filtered_graph: GraphFilter,
            start_zone: str,
            end_zone: str,
            total_drones: int
    ) -> None:
        """Initializes the Solver with the graph, route terminals,
        and fleet size.

        Args:
            filtered_graph: The filtered map graph containing zone and
                link details.
            start_zone: The starting zone identifier.
            end_zone: The destination zone identifier.
            total_drones: The total number of drones available in the fleet.
        """
        self.graph: GraphFilter = filtered_graph
        self.start_zone: str = start_zone
        self.end_zone: str = end_zone
        self.total_drones: int = total_drones

    def _get_transit_cost(self, zone_type: ZoneType) -> float:
        """Determines the transit cost to cross a given zone type.

        Args:
            zone_type: The classification type of the target zone.

        Returns:
            2 if the zone_type is RESTRICTED, 0.99 if it is PRIORITY,
            otherwise 1.
        """
        if zone_type == ZoneType.RESTRICTED:
            return 2.0
        if zone_type == ZoneType.PRIORITY:
            return 0.99
        return 1.0

    def _calculate_bottleneck(self, node_sequence: list[str]) -> int:
        """Calculates the minimum capacity bottleneck across a sequence
        of nodes and links.

        Args:
            node_sequence: A sequential list of zone names representing
                a path.

        Returns:
            The minimum capacity found across all intermediate zones and
            connecting links, or 1 for paths shorter than two nodes.
        """

        if len(node_sequence) < 2:
            return 1

        capacities = []
        for zone_name in node_sequence[1:-1]:
            zone_cap = self.graph.get_zone_capacity(zone_name)
            capacities.append(zone_cap)

        for u, v in zip(node_sequence, node_sequence[1:]):
            capacities.append(self.graph.get_link_capacity(u, v))

        return min(capacities)

    def _dijkstra_search(
            self,
            edge_penalties: dict[tuple[str, str], float] | None = None
            ) -> Path | None:
        """Performs a Dijkstra search with dynamic edge penalties
        to find a single path.

        Args:
            edge_penalties: A dictionary tracking extra cost penalties
                for specific edges to encourage route diversity.

        Returns:
            The discovered Path object if a route exists, otherwise None.
        """
        if edge_penalties is None:
            edge_penalties = {}

        priority_queue = [(0.0, self.start_zone, [self.start_zone])]
        visited_costs = {self.start_zone: 0.0}

        while priority_queue:
            current_cost, current_node, path = heapq.heappop(priority_queue)
            if current_node == self.end_zone:
                bottleneck = self._calculate_bottleneck(path)
                return Path(
                    nodes=path,
                    cost=current_cost,
                    bottleneck_capacity=bottleneck,
                )
            if current_cost > visited_costs[current_node]:
                continue

            for neighbor in self.graph.get_neighbors(current_node):
                zone_type = self.graph.get_zone_type(neighbor)
                step_cost = self._get_transit_cost(zone_type)

                edge = (current_node, neighbor)
                edge_rev = (neighbor, current_node)
                penalty = (edge_penalties.get(edge, 0) +
                           edge_penalties.get(edge_rev, 0))
                new_cost = current_cost + step_cost + penalty

                if new_cost < visited_costs.get(neighbor, float("inf")):
                    visited_costs[neighbor] = new_cost
                    heapq.heappush(
                        priority_queue,
                        (new_cost, neighbor, path + [neighbor])
                        )
        return None

    def _real_cost(self, node_sequence: list[str]) -> float:
        """Calculates the travel cost of a path without any penalties.

        Args:
            node_sequence: A sequential list of zone names.

        Returns:
            The sum of the transit costs of every zone after the first.
        """
        return sum(
            self._get_transit_cost(self.graph.get_zone_type(zone))
            for zone in node_sequence[1:]
        )

    def find_candidate_paths(self, max_paths: int = 10) -> list[Path]:
        """Generates multiple distinct candidate paths using penalised
        routing.

        Args:
            max_paths: The maximum number of paths to attempt to discover.

        Returns:
            A list of discovered candidate Path objects.
        """
        candidate_paths: list[Path] = []
        edge_penal: dict[tuple[str, str], float] = {}

        for _ in range(max_paths):
            path = self._dijkstra_search(edge_penal)

            if not path:
                break
            # The search cost includes the diversity penalties; store
            # the real number of turns so paths can be compared fairly.
            path.cost = self._real_cost(path.nodes)
            if not any(p.nodes == path.nodes for p in candidate_paths):
                candidate_paths.append(path)
            for u, v in zip(path.nodes, path.nodes[1:]):
                edge_penal[(u, v)] = edge_penal.get((u, v), 0.0) + 10
        return candidate_paths

    def distribute_fleet(
                self,
                paths: list[Path],
                total_fleet_size: int
                ) -> dict[Path, int]:
        """Greedily distributes the drone fleet across candidate paths
        based on bottlenecks.

        Args:
            paths: The list of available candidate paths.
            total_fleet_size: The total number of drones available
                to allocate.

        Returns:
            A dictionary mapping each Path object to its assigned
            drone count.
        """
        if not paths:
            return {}
        counts = [0] * len(paths)
        for _ in range(total_fleet_size):
            best = min(
                range(len(paths)),
                key=lambda i: paths[i].cost
                + counts[i] // max(1, paths[i].bottleneck_capacity)
            )
            counts[best] += 1
        return {p: c for p, c in zip(paths, counts) if c > 0}

    def solve(self, max_paths: int = 10) -> dict[Path, int]:
        """Executes the full solving pipeline: path discovery and fleet
        distribution.

        Args:
            max_paths: The maximum number of candidate paths to explore.

        Returns:
            A dictionary mapping each used Path to its number of drones.
        """
        paths = self.find_candidate_paths(max_paths)
        return self.distribute_fleet(paths, self.total_drones)
