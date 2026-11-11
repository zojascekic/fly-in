from dataclasses import dataclass, field
from enum import Enum


class ZoneType(Enum):
    """Enumeration representing the speed and accessibility status of a zone.

    Attributes:
        NORMAL: Standard zone requiring 1 turn to traverse.
        RESTRICTED: High-density zone requiring 2 turns to traverse.
        PRIORITY: Priority path zone.
        BLOCKED: Impassable zone that drones cannot enter.
    """
    NORMAL = "normal"
    RESTRICTED = "restricted"
    PRIORITY = "priority"
    BLOCKED = "blocked"


class DroneStatus(str, Enum):
    """Enumeration representing the current state of a drone.

    Attributes:
        ACTIVE: Drone is resting in a zone and can move this turn.
        IN_TRANSIT: Drone is on a connection toward a restricted zone.
        WAITING: Drone tried to move but was blocked by capacity.
        COMPLETED: Drone has reached the end zone.
    """
    ACTIVE = "ACTIVE"
    IN_TRANSIT = "IN_TRANSIT"
    WAITING = "waiting"
    COMPLETED = "COMPLETED"


@dataclass
class Zone:
    """Represents a coordinate node within the fly-in routing network.

    Attributes:
        name: Unique string identifier for the zone.
        x: Horizontal coordinate in grid space.
        y: Vertical coordinate in grid space.
        is_start: True if this zone is the designated drone origin hub.
        is_end: True if this zone is the final drone destination hub.
        max_drones: Maximum concurrent drone occupancy limit.
        zone_type: Traversal properties dictated by ZoneType enum.
        color: Optional hex or string display color for rendering.
    """
    name: str
    x: int
    y: int
    is_start: bool = False
    is_end: bool = False
    max_drones: int = 1
    zone_type: ZoneType = ZoneType.NORMAL
    color: str | None = None


@dataclass
class Connection:
    """Represents a bidirectional edge between two zones in the map network.

    Attributes:
        zone1: Name of the first connected zone.
        zone2: Name of the second connected zone.
        max_link_capacity: Maximum number of drones traversing the link
            simultaneously per turn.
    """
    zone1: str
    zone2: str
    max_link_capacity: int = 1


@dataclass
class Drone:
    """Represents an active drone traversing through the network.

    Attributes:
        id: Unique numerical identifier for the drone.
        path: The route assigned to the drone by the solver.
        node_index: Index in path.nodes of the last zone the drone entered.
        current_zone: Name of the zone where the drone currently resides.
        status: Current state of the drone.
        target_zone: Name of the restricted zone the drone is flying
            toward, or None when not in transit.
        link: The connection the drone is currently on, or None.
    """
    id: int
    path: "Path"
    node_index: int = 0
    current_zone: str = ""
    status: DroneStatus = DroneStatus.ACTIVE
    target_zone: str | None = None
    link: frozenset[str] | None = None

    def __post_init__(self) -> None:
        """Places the drone on the first zone of its path if no
        current zone was given."""
        if not self.current_zone:
            self.current_zone = self.path.nodes[0]

    @property
    def has_next(self) -> bool:
        """Checks if the drone still has zones left on its path.

        Returns:
            True if there is a next zone, otherwise False.
        """
        return self.node_index + 1 < len(self.path.nodes)

    @property
    def next_zone(self) -> str:
        """Retrieves the next zone on the drone's path.

        Returns:
            Name of the zone after the current position.
        """
        return self.path.nodes[self.node_index + 1]

    @property
    def remaining_steps(self) -> int:
        """Calculates how many moves are left until the end of the path.

        Returns:
            The number of remaining edges on the path.
        """
        return len(self.path.nodes) - 1 - self.node_index

    @property
    def occupied_zone(self) -> str:
        """Determines which zone the drone counts against for capacity.

        Returns:
            The target zone while in transit, otherwise the current zone.
        """
        if self.status == DroneStatus.IN_TRANSIT and self.target_zone:
            return self.target_zone
        return self.current_zone

    def wait(self) -> None:
        """Marks the drone as waiting for this turn."""
        self.status = DroneStatus.WAITING

    def depart(self, restricted: bool) -> str:
        """Moves the drone toward the next zone on its path.

        Entering a normal zone happens in one turn. Entering a restricted
        zone puts the drone in transit on the connection for one turn.

        Args:
            restricted: True if the next zone is a restricted zone.

        Returns:
            The move token for the output, e.g. 'D1-roof' or 'D1-a-roof'.
        """
        nxt = self.next_zone
        link = frozenset((self.current_zone, nxt))
        if restricted:
            output = f"D{self.id}-{self.current_zone}-{nxt}"
            self.status = DroneStatus.IN_TRANSIT
            self.target_zone = nxt
            self.link = link
        else:
            output = f"D{self.id}-{nxt}"
            self.status = DroneStatus.ACTIVE
            self.current_zone = nxt
        self.node_index += 1
        return output

    def land(self) -> str:
        """Finishes an in-transit move into a restricted zone.

        Returns:
            The move token for the output, e.g. 'D1-roof'.
        """
        assert self.target_zone is not None
        self.current_zone = self.target_zone
        self.target_zone = None
        self.link = None
        self.status = DroneStatus.ACTIVE
        return f"D{self.id}-{self.current_zone}"


@dataclass
class NetworkMap:
    """Graph structure holding all nodes, connections, and metadata.

    Attributes:
        nb_drones: Total number of drones to be routed through the network.
        start_zone: Name identifier of the initial starting hub.
        end_zone: Name identifier of the destination hub.
        zones_dict: Map of zone names to Zone instances for O(1)
            attribute access.
        connections_list: Collection of bidirectional connections
            defining map edges.
    """
    nb_drones: int | None
    start_zone: str | None
    end_zone: str | None
    zones_dict: dict[str, Zone] = field(default_factory=dict)
    connections_list: list[Connection] = field(default_factory=list)


@dataclass
class Path:
    """Represents a specific route for drone logistics.

    Attributes:
        nodes: A sequential list of zone identifiers forming the path.
        cost: The base transit cost to traverse the path.
        bottleneck_capacity: The maximum number of drones that can
            transit bottlenecks simultaneously.
    """
    nodes: list[str]
    cost: float
    bottleneck_capacity: int = 1

    def __hash__(self) -> int:
        """Hashes the path by its sequence of nodes.

        Returns:
            Hash of the node list converted to an immutable tuple.
        """
        return hash(tuple(self.nodes))

    def __eq__(self, other: object) -> bool:
        """Compares two paths by their sequence of nodes.

        Args:
            other: The object to compare with.

        Returns:
            True if other is a Path with the same nodes, otherwise False.
        """
        if not isinstance(other, Path):
            return False
        return self.nodes == other.nodes
