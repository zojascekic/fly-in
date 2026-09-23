from models import NetworkMap, Zone, Connection, ZoneType
from exceptions import MapParsingError


class MapParser:
    def __init__(self, file_path: str) -> None:
        self.file_path = file_path
        self.current_line_num: int = 0
        self.line_content: str = ""

        self.nb_drones: int | None = None
        self.start_zone: str | None = None
        self.end_zone: str | None = None

        self.parsed_zones: dict[str, Zone] = {}
        self.parsed_connections: list[Connection] = []
        self.registered_edges: set[tuple[str, str]] = set()

    def _clean_line(self, line: str) -> str:
        line_without_comm = line.split("#", 1)
        clean_line = line_without_comm[0].strip()
        return clean_line

    def _parse_header(self, line: str) -> None:
        try:
            num_drones = int(line.split(":")[1].strip())
            if num_drones <= 0:
                self._raise_error("Drone count must be a positive integer")
            self.nb_drones = num_drones
        except (IndexError, ValueError):
            self._raise_error("Invalid drone count in header; "
                              "expected a positive integer")

    def _raise_error(self, message: str) -> None:
        raise MapParsingError(
             message,
             self.current_line_num,
             self.line_content
             )

    def _parse_zone(self, line: str) -> None:
        prefix, body = line.split(":", 1)  # list prefix, body
        prefix = prefix.strip()  # just prefix
        body = body.strip()

        has_open = "[" in body
        has_close = "]" in body

        if has_open != has_close:
            self._raise_error("Invalid bracket syntax; expected '[metadata]'")

        max_drones = 1
        zone_type = "normal"
        color = None

        if has_open and has_close:
            start = body.find("[") + 1
            end = body.rfind("]")
            if start > end:
                self._raise_error("Malformed bracket structure")
            metadata = body[start:end].strip()
            if not metadata:
                self._raise_error("Metadata brackets cannot be empty")

            if body[end + 1:].strip():
                self._raise_error("Unexpected content after metadata")

            parsed_metadata = metadata.split()
            for pair in parsed_metadata:
                if "=" not in pair:
                    self._raise_error(f"Invalid syntax for pair {pair}, "
                                      f"expected key=value")
                key, value = pair.split("=", 1)
                if value == "":
                    self._raise_error("Metadata has to have key=value")
                if key == "color":
                    color = value
                elif key == "zone":
                    if value not in ("normal",
                                     "restricted",
                                     "blocked",
                                     "priority"
                                     ):
                        self._raise_error(f"Invalid zone type '{value}'")
                    zone_type = value
                elif key == "max_drones":
                    try:
                        max_drones = int(value)
                    except ValueError:
                        self._raise_error("max_drones must be an integer")
                    if max_drones <= 0:
                        self._raise_error("max_drones must "
                                          "be positive integer")
                else:
                    self._raise_error("Invalid key for metadata")
            core_part = body[:start-1].strip()
        else:
            core_part = body.strip()
        properties = core_part.split()
        if len(properties) < 3:
            self._raise_error("Zone definition requires at "
                              "least a name, x, and y coordinate")
        elif len(properties) > 3:
            self._raise_error("Invalid zone definition: unexpected extra "
                              "parameters or spaces in name")
        zone_name = properties[0].strip("\"'")
        if "-" in zone_name:
            self._raise_error("Zone name must not contain '-'")
        if zone_name in self.parsed_zones:
            self._raise_error("Zone name must be unique")

        x_coord = 0
        y_coord = 0
        try:
            x_coord = int(properties[1])
            y_coord = int(properties[2])
        except ValueError:
            self._raise_error("Invalid x or y coordinate -"
                              " they must be integers")
        if prefix == "start_hub":
            if self.start_zone is not None:
                self._raise_error("Start hub already exists.")
            else:
                self.start_zone = zone_name
        elif prefix == "end_hub":
            if self.end_zone is not None:
                self._raise_error("End hub already exists.")
            else:
                self.end_zone = zone_name

        new_zone = Zone(
            name=zone_name,
            x=x_coord,
            y=y_coord,
            is_start=(prefix == "start_hub"),
            is_end=(prefix == "end_hub"),
            max_drones=max_drones,
            zone_type=ZoneType[zone_type.upper()],
            color=color
        )
        self.parsed_zones[zone_name] = new_zone

    def _parse_connection(self, line: str) -> None:
        _, body = line.split(":", 1)  # list prefix, body
        body = body.strip()

        has_open = "[" in body
        has_close = "]" in body
        max_link_capacity = 1

        if has_open != has_close:
            self._raise_error("Invalid bracket syntax for metadata")

        if has_open and has_close:
            start = body.find("[")
            end = body.rfind("]")
            if start >= end:
                self._raise_error("Malformed bracket structure")
            metadata = body[start+1:end]
            if not metadata:
                self._raise_error("Metadata brackets cannot be empty")

            connection_part = body[:start].strip()

            if body[end + 1:].strip():
                self._raise_error("Unexpected trailing content after metadata")

            parsed_metadata = metadata.split()
            for pair in parsed_metadata:
                if "=" not in pair:
                    self._raise_error(f"Invalid metadata format '{pair}'; "
                                      f"expected key=value")
                key, value = pair.split("=", 1)
                if value == "":
                    self._raise_error("Metadata has to have key=value")
                if key == "max_link_capacity":
                    try:
                        max_link_capacity = int(value)
                    except ValueError:
                        self._raise_error("max_link_capacity "
                                          "must be an integer")
                    if max_link_capacity <= 0:
                        self._raise_error("max_link_capacity must be "
                                          "a positive integer")
                else:
                    self._raise_error("Invalid key name, "
                                      "expected 'max_link_capacity'")
        else:
            connection_part = body.strip()

        if len(connection_part.split()) > 1:
            self._raise_error("Unexpected extra text in connection definition"
                              " or no '-' in connection definition")

        connection_zones = connection_part.split("-")
        if (len(connection_zones) != 2
                or not connection_zones[0].strip()
                or not connection_zones[1].strip()):
            self._raise_error("Connection must be in format <name1>-<name2>")

        name1, name2 = connection_zones[0].strip(), connection_zones[1].strip()

        if name1 not in self.parsed_zones or name2 not in self.parsed_zones:
            self._raise_error("Zone name in connection is not registered")
        elif name1 == name2:
            self._raise_error("Self-connecting edges are not allowed")

        duplicate_exists = any(
            (conn.zone1 == name1 and conn.zone2 == name2) or
            (conn.zone1 == name2 and conn.zone2 == name1)
            for conn in self.parsed_connections
        )
        if duplicate_exists:
            self._raise_error("Connection already exists")

        new_connection = Connection(zone1=name1,
                                    zone2=name2,
                                    max_link_capacity=max_link_capacity
                                    )
        self.parsed_connections.append(new_connection)

    def parse(self) -> NetworkMap:
        with open(self.file_path) as file:
            for line in file:
                self.current_line_num += 1
                self.line_content = line
                cleaned_line = self._clean_line(line)
                if not cleaned_line:
                    continue
                if self.nb_drones is None:
                    if cleaned_line.startswith("nb_drones:"):
                        self._parse_header(cleaned_line)
                    else:
                        self._raise_error("The first valid line in the "
                                          "file must define 'nb_drones:'")
                elif cleaned_line.startswith(("hub:",
                                              "start_hub:",
                                              "end_hub:")):
                    self._parse_zone(cleaned_line)
                elif cleaned_line.startswith("connection:"):
                    self._parse_connection(cleaned_line)
                else:
                    self._raise_error("Unrecognized line format")
        if self.start_zone is None or self.end_zone is None:
            self._raise_error("A map must have both start and end zone")

        return NetworkMap(
            self.nb_drones,
            self.start_zone,
            self.end_zone,
            self.parsed_zones,
            self.parsed_connections
        )
