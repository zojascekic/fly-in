from models import NetworkMap, Zone, Connection, ZoneType
from collections import deque


class GraphFilter:
    """Filters a network map graph by removing
    blocked zones and validating connectivity.

    Attributes:
        _original_map (NetworkMap): The source
            network map before filtering.
        _filtered_zones (dict[str, Zone]):
            Dictionary of active, non-blocked zones.
        _filtered_connections (list[Connection]):
            List of connections between active zones.
        _adjacency (dict[str, list[str]]):
            Adjacency list of the filtered graph.
    """
    def __init__(self, network_map: NetworkMap) -> None:
        """Initializes the GraphFilter with a map.

        Args:
            network_map: The source NetworkMap
                containing zones and connections.
        """
        self._original_map: NetworkMap = network_map
        self._filtered_zones: dict[str, Zone] = {}
        self._filtered_connections: list[Connection] = []
        self._adjacency: dict[str, list[str]] = {}

    def _filter_blocked_zones(self) -> None:
        """Removes zones marked as BLOCKED from map."""
        for zone_name, zone in self._original_map.zones_dict.items():
            if zone.zone_type != ZoneType.BLOCKED:
                self._filtered_zones[zone_name] = zone

    def _filter_connections(self) -> None:
        """Filters connections where both endpoints
        are active zones.
        """
        for connection in self._original_map.connections_list:
            if ((connection.zone1 in self._filtered_zones)
                    and (connection.zone2 in self._filtered_zones)):
                self._filtered_connections.append(connection)

    def _build_filtered_adjacency(self) -> None:
        """Builds adjacency list for filtered graph."""
        for zone_name in self._filtered_zones:
            self._adjacency[zone_name] = []
        for connection in self._filtered_connections:
            self._adjacency[connection.zone1].append(connection.zone2)
            self._adjacency[connection.zone2].append(connection.zone1)

    def _validate_reachability(self) -> bool:
        """Validates if a valid path exists
        between start and end hub using BFS.

        Returns:
            True if route exists, otherwise False.
        """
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
        """Executes filtering and validation.

        Returns:
            True if filtering succeeds and
            terminals are reachable, else False.
        """
        self._filter_blocked_zones()
        if (self._original_map.start_zone not in self._filtered_zones
                or self._original_map.end_zone not in self._filtered_zones):
            return False
        self._filter_connections()
        self._build_filtered_adjacency()
        return self._validate_reachability()

    def get_zone_capacity(self, zone_name: str) -> int:
        """Retrieves max drone capacity for zone.

        Args:
            zone_name: The target zone identifier.

        Returns:
            Max drones allowed in the zone.
        """
        return self._filtered_zones[zone_name].max_drones

    def get_link_capacity(self, zone1: str, zone2: str) -> int:
        """Retrieves max link capacity between zones.

        Args:
            zone1: First zone identifier.
            zone2: Second zone identifier.

        Returns:
            Max link capacity, or 1 if not found.
        """
        for conn in self._filtered_connections:
            if ((conn.zone1 == zone1 and conn.zone2 == zone2) or
                    (conn.zone1 == zone2 and conn.zone2 == zone1)):
                return conn.max_link_capacity
        return 1

    def get_neighbors(self, zone_name: str) -> list[str]:
        """Retrieves neighboring zones.

        Args:
            zone_name: The target zone identifier.

        Returns:
            List of neighboring zone identifiers.
        """
        return self._adjacency.get(zone_name, [])

    def get_zone_type(self, zone_name: str) -> ZoneType:
        """Retrieves operational classification.

        Args:
            zone_name: The target zone identifier.

        Returns:
            The ZoneType enumeration value.
        """
        return self._filtered_zones[zone_name].zone_type
