from models import NetworkMap, Zone, Connection, ZoneType
from exceptions import MapParsingError


class MapParser:
    """Parser for network map definition files.

    Handles reading, tokenizing, and validating network map files containing
    header parameters, zone definitions, and bidirectional connection links.

    Attributes:
        file_path: The file system path to the network map definition file.
    """
    def __init__(self, file_path: str) -> None:
        """Initializes the MapParser with a target file path and default state.

        Args:
            file_path: Path to the network map definition file to parse.
        """
        self.file_path = file_path
        self._current_line_num: int = 0
        self._line_content: str = ""

        self._nb_drones: int | None = None
        self._start_zone: str | None = None
        self._end_zone: str | None = None

        self._parsed_zones: dict[str, Zone] = {}
        self._parsed_connections: list[Connection] = []
        self._registered_edges: set[tuple[str, str]] = set()

    def _clean_line(self, line: str) -> str:
        """Strips inline comments and surrounding whitespace from a raw line.

        Args:
            line: The raw string read directly from the map file.

        Returns:
            A cleaned string with comments removed and extra spaces stripped.
        """
        line_without_comm = line.split("#", 1)
        clean_line = line_without_comm[0].strip()
        return clean_line

    def _parse_header(self, line: str) -> None:
        """Parses and validates the drone count header line.

        Args:
            line: Cleaned header line (e.g., 'nb_drones: 4').

        Raises:
            MapParsingError: If the drone count is non-integer, missing, or
                not a positive integer.
        """
        try:
            num_drones = int(line.split(":")[1].strip())
            if num_drones <= 0:
                self._raise_error("Drone count must be a positive integer")
            self._nb_drones = num_drones
        except (IndexError, ValueError):
            self._raise_error("Invalid drone count in header; "
                              "expected a positive integer")

    def _raise_error(self, message: str) -> None:
        """Raises a MapParsingError with contextual line information.

        Args:
            message: Explanation of the parsing or validation failure.

        Raises:
            MapParsingError: Always raised with current line context.
        """
        raise MapParsingError(
             message,
             self._current_line_num,
             self._line_content
             )

    def _parse_zone(self, line: str) -> None:
        """Parses and validates a zone definition line and stores the zone.

        Extracts positional zone arguments (name, x, y) as well as optional
        bracketed metadata key-value pairs (color, zone type, max_drones).

        Args:
            line: Cleaned line containing a hub definition.

        Raises:
            MapParsingError: If syntax is invalid, brackets are malformed,
                coordinates/metadata are wrong types, or zone
                rules are violated (e.g., duplicate names,
                missing/duplicate start/end hubs).
        """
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
            seen_keys: set[str] = set()
            for pair in parsed_metadata:
                if "=" not in pair:
                    self._raise_error(f"Invalid syntax for pair {pair}, "
                                      f"expected key=value")
                key, value = pair.split("=", 1)
                if key in seen_keys:
                    self._raise_error(f"Duplicate metadata key '{key}'")
                seen_keys.add(key)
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
                    if prefix in ("start_hub", "end_hub"):
                        # Start and end have no capacity limit: the
                        # subject says this value is simply ignored.
                        continue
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
        if zone_name in self._parsed_zones:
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
            if self._start_zone is not None:
                self._raise_error("Start hub already exists.")
            else:
                self._start_zone = zone_name
        elif prefix == "end_hub":
            if self._end_zone is not None:
                self._raise_error("End hub already exists.")
            else:
                self._end_zone = zone_name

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
        self._parsed_zones[zone_name] = new_zone

    def _parse_connection(self, line: str) -> None:
        """Parses and validates a connection line and stores the link.

        Validates connection formatting, ensures both referenced zones exist,
        prevents self-loops/duplicates, and extracts optional
        link capacity metadata.

        Args:
            line: Cleaned line defining a connection between two zones.

        Raises:
            MapParsingError: If connection format is invalid, zones
                            are unregistered, a self-connection/duplicate
                            is declared, or capacity is non-positive.
        """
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
            seen_keys: set[str] = set()
            for pair in parsed_metadata:
                if "=" not in pair:
                    self._raise_error(f"Invalid metadata format '{pair}'; "
                                      f"expected key=value")
                key, value = pair.split("=", 1)
                if key in seen_keys:
                    self._raise_error(f"Duplicate metadata key '{key}'")
                seen_keys.add(key)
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

        if name1 not in self._parsed_zones or name2 not in self._parsed_zones:
            self._raise_error("Zone name in connection is not registered")
        elif name1 == name2:
            self._raise_error("Self-connecting edges are not allowed")

        duplicate_exists = any(
            (conn.zone1 == name1 and conn.zone2 == name2) or
            (conn.zone1 == name2 and conn.zone2 == name1)
            for conn in self._parsed_connections
        )
        if duplicate_exists:
            self._raise_error("Connection already exists")

        new_connection = Connection(zone1=name1,
                                    zone2=name2,
                                    max_link_capacity=max_link_capacity
                                    )
        self._parsed_connections.append(new_connection)

    def parse(self) -> NetworkMap:
        """Reads the map file line-by-line and constructs a
        NetworkMap instance.

        Returns:
            NetworkMap: The fully populated and validated map object containing
                        drone count, start/end zones, zones dictionary,
                        and connections list.

        Raises:
            MapParsingError: If any line in the map file fails structural or
            logical validation.
            FileNotFoundError: If the specified `file_path` cannot be opened.
        """
        with open(self.file_path) as file:
            for line in file:
                self._current_line_num += 1
                self._line_content = line.strip()
                cleaned_line = self._clean_line(line)
                if not cleaned_line:
                    continue
                if self._nb_drones is None:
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
        if self._nb_drones is None:
            self._raise_error("Map is empty: missing 'nb_drones:' line")
        if self._start_zone is None or self._end_zone is None:
            self._raise_error("A map must have both start and end zone")

        return NetworkMap(
            nb_drones=self._nb_drones,
            start_zone=self._start_zone,
            end_zone=self._end_zone,
            zones_dict=self._parsed_zones,
            connections_list=self._parsed_connections
        )
