from models import NetworkMap, Zone, Connection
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
            self._raise_error("Invalid drone count in header;"
                              "expected a positive integer")

    def _raise_error(self, message: str) -> MapParsingError:
        return MapParsingError(
             message,
             self.current_line_num,
             self.line_content
             )

    # def _parse_zone(self, line: str) -> None:
    #     prefix, body = line.split(":", 1)  # list prefix, body
    #     body_parts = body.split()
    #     prefix = prefix.strip()  # just prefix

    #     if len(body_parts) < 3:
    #         self._raise_error("Zone definition requires"
    #                           " at least a name, x, and y coordinate")

    #     zone_name = body_parts[0]
    #     if ("-" or " ") in zone_name:
    #         self._raise_error("Zone name must not contain '-'")
    #     if zone_name in self.parsed_zones:
    #         self._raise_error("Zone name must be unique")

    #     try:
    #         x_coord = int(body_parts[1])
    #         y_coord = int(body_parts[2])
    #     except ValueError:
    #         self._raise_error("Invalid x or y coordinate -"
    #                           " they must be numeric")
    #     if prefix == "start_hub":
    #         if self.start_zone is not None:
    #             self._raise_error("Start hub already exists.")
    #         else:
    #             self.start_zone = zone_name
    #     elif prefix == "end_hub":
    #         if self.end_zone is not None:
    #             self._raise_error("End hub already exists.")
    #         else:
    #             self.end_zone = zone_name
    # # todo: parse metadata and make a zone, add it to dict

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
                        self._raise_error("The first valid ine in the"
                                          "file must define 'nb_drones:'")
                # elif cleaned_line.startswith(("hub:",
                #                               "start_hub:",
                #                               "end_hub:")):
                    # self._parse_zone(cleaned_line)
                # elif cleaned_line.startswith("connection:"):
                #     self._parse_connection(cleaned_line)
                # else:
                #     self._raise_error("Unrecognized line format")

        return NetworkMap(
            self.nb_drones,
            self.start_zone,
            self.end_zone,
            self.parsed_zones,
            self.parsed_connections
        )
