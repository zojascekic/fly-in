from models import NetworkMap, Zone, Connection, ZoneType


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
        

    # def _validate_reachability(self) -> bool
    # def filter_graph(self) -> bool:
