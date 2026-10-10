from models import NetworkMap, Zone, Connection, ZoneType
from collections import deque


class GraphFilter:
    def __init__(self, network_map: NetworkMap) -> None:
        self._original_map: NetworkMap = network_map
        self._filtered_zones: dict[str, Zone] = {}
        self._filtered_connections: list[Connection] = []
        self._adjacency: dict[str, list[str]] = {}

    def _filter_blocked_zones(self) -> None:
        for zone_name, zone in self._original_map.zones_dict.items():
            if zone.zone_type != ZoneType.BLOCKED:
                self._filtered_zones[zone_name] = zone

    def _filter_connections(self) -> None:
        for connection in self._original_map.connections_list:
            if ((connection.zone1 in self._filtered_zones)
                    and (connection.zone2 in self._filtered_zones)):
                self._filtered_connections.append(connection)

    def _build_filtered_adjacency(self) -> None:
        for zone_name in self._filtered_zones:
            self._adjacency[zone_name] = []
        for connection in self._filtered_connections:
            self._adjacency[connection.zone1].append(connection.zone2)
            self._adjacency[connection.zone2].append(connection.zone1)

    def _validate_reachability(self) -> bool:
        start_hub = self._original_map.start_zone
        end_hub = self._original_map.end_zone

        if (start_hub not in self._adjacency
                or end_hub not in self._adjacency):
            return False
        queue = deque([start_hub])
        visited = {start_hub}

        while queue:
            current = queue.popleft()
            if current == end_hub:
                return True

            neighbors = self._adjacency[current]
            for neighbor in neighbors:
                if neighbor not in visited:
                    visited.add(neighbor)
                    queue.append(neighbor)
        return False

    def filter_graph(self) -> bool:
        self._filter_blocked_zones()
        if (self._original_map.start_zone not in self._filtered_zones
                or self._original_map.end_zone not in self._filtered_zones):
            return False
        self._filter_connections()
        self._build_filtered_adjacency()
        return self._validate_reachability()

    def get_zone_capacity(self, zone_name: str) -> int:
        return self._filtered_zones[zone_name].max_drones

    def get_link_capacity(self, zone1: str, zone2: str) -> int:
        for conn in self._filtered_connections:
            if ((conn.zone1 == zone1 and conn.zone2 == zone2) or
                    (conn.zone1 == zone2 and conn.zone2 == zone1)):
                return conn.max_link_capacity
        return 1

    def get_neighbors(self, zone_name: str) -> list[str]:
        return self._adjacency.get(zone_name, [])

    def get_zone_type(self, zone_name: str) -> ZoneType:
        return self._filtered_zones[zone_name].zone_type
