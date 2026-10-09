from filter import GraphFilter, ZoneType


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
        capacities = []
        for zone_name in node_sequence:
            zone_cap = self.graph._filtered_zones[zone_name].max_drones
            capacities.append(zone_cap)

        for i in range(len(node_sequence) - 1):
            u, v = node_sequence[i], node_sequence[i + 1]
            link_cap = self.graph.get_link_capacity(u, v)
            capacities.append(link_cap)

        return min(capacities)
