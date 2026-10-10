from filter import GraphFilter
from models import ZoneType, Path
import heapq


class Solver:
    def __init__(
            self,
            filtered_graph: GraphFilter,
            start_zone: str,
            end_zone: str,
            total_drones: int
    ) -> None:
        self.graph: GraphFilter = filtered_graph
        self.start_zone: str = start_zone
        self.end_zone: str = end_zone
        self.total_drones: int = total_drones

    def _get_transit_cost(self, zone_type: ZoneType) -> int:
        if zone_type == ZoneType.RESTRICTED:
            return 2
        return 1

    def _calculate_bottleneck(self, node_sequence: list[str]) -> int:
        if not node_sequence:
            return 1
        capacities = []
        for zone_name in node_sequence:
            zone_cap = self.graph.get_zone_capacity(zone_name)
            capacities.append(zone_cap)

        for i in range(len(node_sequence) - 1):
            u, v = node_sequence[i], node_sequence[i + 1]
            link_cap = self.graph.get_link_capacity(u, v)
            capacities.append(link_cap)

        return min(capacities)

    def _dijkstra_search(
            self,
            edge_penalties: dict[tuple[str, str], float] | None = None
            ) -> Path | None:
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
                    assigned_drones=[]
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

    def find_candidate_paths(
            self,
            max_paths: int = 10,
            total_fleet_size: int | None = None
            ) -> list[Path]:
        candidate_paths: list[Path] = []
        edge_penalties: dict[tuple[str, str], float] = {}

        for _ in range(max_paths):
            path = self._dijkstra_search(edge_penalties)

            if not path:
                break

            candidate_paths.append(path)
            if total_fleet_size is not None:
                total_cap = sum(p.bottleneck_capacity for p in candidate_paths)
                if total_cap >= total_fleet_size:
                    break
            for i in range(len(path.nodes) - 1):
                u = path.nodes[i]
                v = path.nodes[i + 1]
                edge_penalties[(u, v)] = edge_penalties.get((u, v), 0.0) + 10
                edge_penalties[(v, u)] = edge_penalties.get((v, u), 0.0) + 10
        return candidate_paths

    # def distribute_fleet(self) -> None
    # def solve(self) -> None
