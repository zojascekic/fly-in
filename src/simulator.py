from filter import GraphFilter
from models import ZoneType, DroneStatus, Drone, Path
import sys


class DroneSimulator:
    """Turn-based simulator that moves drones along their assigned paths.

    Enforces zone and connection capacities each turn and produces the
    move tokens printed for every turn.

    Attributes:
        graph: The filtered map graph containing capacities.
        current_turn: Number of turns simulated so far.
        drones: Drones that have not reached the end zone yet.
        completed_drones: Drones that have reached the end zone.
    """
    def __init__(
            self,
            distribution: dict[Path, int],
            graph: GraphFilter,
            end_zone: str
            ) -> None:
        """Initializes the simulator and creates one drone per assigned
        slot in the distribution.

        Args:
            distribution: The solver output mapping each Path to its
                number of drones.
            graph: The filtered map graph containing capacities.
            end_zone: Name identifier of the destination hub.
        """
        self.graph: GraphFilter = graph
        self._end: str = end_zone
        self.current_turn: int = 0
        self.drones: list[Drone] = []
        self.completed_drones: list[Drone] = []
        # IDs of drones that promised (last turn) to leave their
        # restricted zone this turn, so another drone could fly toward it.
        self._promised: set[int] = set()
        # Per-turn bookkeeping, reset at the start of every step().
        self._done: set[int] = set()
        self._leaving: dict[str, int] = {}
        self._next_links: dict[frozenset[str], int] = {}

        # Hand out drones round-robin over the paths, so the first
        # drones take different paths instead of queueing on one.
        remaining = dict(distribution)
        drone_id_counter = 1
        while drone_id_counter <= sum(distribution.values()):
            for path in remaining:
                if remaining[path] > 0:
                    self.drones.append(Drone(id=drone_id_counter, path=path))
                    remaining[path] -= 1
                    drone_id_counter += 1

    def _snapshot_usage(self
                        ) -> tuple[dict[str, int], dict[frozenset[str], int]]:
        """Counts current zone occupancy and connection usage.

        Returns:
            A tuple of (drones per zone, drones per connection) at the
            start of the turn.
        """
        occupancy: dict[str, int] = {}
        link_use: dict[frozenset[str], int] = {}
        for drone in self.drones:
            zone = drone.occupied_zone
            occupancy[zone] = occupancy.get(zone, 0) + 1
            if drone.link is not None:
                link_use[drone.link] = link_use.get(drone.link, 0) + 1
        return occupancy, link_use

    def _can_enter(
            self,
            curr: str,
            nxt: str,
            occupancy: dict[str, int],
            link_use: dict[frozenset[str], int]
            ) -> bool:
        """Checks if a drone may move from one zone into the next.

        Args:
            curr: Name of the zone the drone is leaving.
            nxt: Name of the zone the drone wants to enter.
            occupancy: Current number of drones per zone.
            link_use: Current number of drones per connection.

        Returns:
            True if both the connection and the target zone have free
            capacity (the end zone is unlimited), otherwise False.
        """
        link = frozenset((curr, nxt))
        if link_use.get(link, 0) >= self.graph.get_link_capacity(curr, nxt):
            return False
        if nxt == self._end:
            return True
        if self.graph.get_zone_type(nxt) == ZoneType.RESTRICTED:
            return self._restricted_has_room(nxt, occupancy)
        return occupancy.get(nxt, 0) < self.graph.get_zone_capacity(nxt)

    def _restricted_has_room(
            self,
            zone: str,
            occupancy: dict[str, int]
            ) -> bool:
        """Checks if a drone leaving now can land in a restricted zone
        next turn.

        The drone lands one turn later and cannot wait on the
        connection, so the zone must have room next turn. Drones that
        already promised to leave the zone next turn are not counted.
        If the zone is still full, one more drone inside is asked to
        promise to leave.

        Args:
            zone: Name of the restricted zone.
            occupancy: Current number of drones per zone (drones in
                transit count against the zone they fly toward).

        Returns:
            True if there will be room next turn, otherwise False.
        """
        staying = occupancy.get(zone, 0) - self._leaving.get(zone, 0)
        if staying < self.graph.get_zone_capacity(zone):
            return True
        return self._promise_leaver(zone, occupancy)

    def _promise_leaver(
            self,
            zone: str,
            occupancy: dict[str, int]
            ) -> bool:
        """Finds a drone in a restricted zone that is sure to leave
        next turn, and reserves its next step.

        Only drones that already had their move this turn are chosen,
        so their plans cannot change anymore. The next zone must be the
        end zone, or a non-restricted zone with a free place right now.
        That place is reserved (counted as occupied) so no other drone
        can take it, and the promised drone moves first next turn.

        Args:
            zone: Name of the restricted zone that is full.
            occupancy: Current number of drones per zone, updated in
                place with the reservation.

        Returns:
            True if a drone promised to leave, otherwise False.
        """
        for drone in self.drones:
            if (drone.current_zone != zone
                    or drone.status == DroneStatus.IN_TRANSIT
                    or drone.id not in self._done
                    or drone.id in self._promised
                    or not drone.has_next):
                continue
            nxt = drone.next_zone
            link = frozenset((zone, nxt))
            if (self._next_links.get(link, 0)
                    >= self.graph.get_link_capacity(zone, nxt)):
                continue
            if nxt != self._end:
                if self.graph.get_zone_type(nxt) == ZoneType.RESTRICTED:
                    continue
                if (occupancy.get(nxt, 0)
                        >= self.graph.get_zone_capacity(nxt)):
                    continue
                occupancy[nxt] = occupancy.get(nxt, 0) + 1
            self._promised.add(drone.id)
            self._leaving[zone] = self._leaving.get(zone, 0) + 1
            self._next_links[link] = self._next_links.get(link, 0) + 1
            return True
        return False

    def _try_move(
            self,
            drone: Drone,
            occupancy: dict[str, int],
            link_use: dict[frozenset[str], int],
            ) -> str | None:
        """Attempts to move a drone one step and updates usage counters.

        Args:
            drone: The drone to move.
            occupancy: Current number of drones per zone, updated in place.
            link_use: Current number of drones per connection, updated
                in place.

        Returns:
            The move token if the drone moved, otherwise None.
        """
        if not drone.has_next:
            return None
        curr, nxt = drone.current_zone, drone.next_zone
        if not self._can_enter(curr, nxt, occupancy, link_use):
            drone.wait()
            return None
        link = frozenset((curr, nxt))
        occupancy[curr] -= 1
        occupancy[nxt] = occupancy.get(nxt, 0) + 1
        link_use[link] = link_use.get(link, 0) + 1
        restricted = self.graph.get_zone_type(nxt) == ZoneType.RESTRICTED
        return drone.depart(restricted)

    def _retire_finished_drones(self) -> None:
        """Moves drones sitting in the end zone to completed_drones."""
        still_flying: list[Drone] = []
        for drone in self.drones:
            if (drone.current_zone == self._end
                    and drone.status != DroneStatus.IN_TRANSIT):
                drone.status = DroneStatus.COMPLETED
                self.completed_drones.append(drone)
            else:
                still_flying.append(drone)
        self.drones = still_flying

    def step(self) -> list[str]:
        """Simulates a single turn.

        In-transit drones land first and free their connection for this
        same turn. Then drones that promised last turn to leave a
        restricted zone move, then the remaining drones, starting with
        those closest to the end zone.

        Returns:
            The move tokens of this turn, sorted by drone ID.
        """
        moves: list[tuple[int, str]] = []
        occupancy, link_use = self._snapshot_usage()
        must_move = self._promised
        self._promised = set()
        self._done = set()
        self._leaving = {}
        self._next_links = {}

        for drone in self.drones:
            if drone.status == DroneStatus.IN_TRANSIT:
                if drone.link is not None:
                    link_use[drone.link] -= 1
                moves.append((drone.id, drone.land()))
                self._done.add(drone.id)
        movers = sorted(
            (drone for drone in self.drones if drone.id not in self._done),
            key=lambda drone: (drone.id not in must_move,
                               drone.remaining_steps))
        for drone in movers:
            token = self._try_move(drone, occupancy, link_use)
            if token is not None:
                moves.append((drone.id, token))
            self._done.add(drone.id)
        self._retire_finished_drones()
        self.current_turn += 1
        return [token for _, token in sorted(moves)]

    def run(self) -> None:
        """Runs turns until every drone is delivered and prints each turn.

        Raises:
            RuntimeError: If no drone can move and none is in flight.
        """
        while self.drones:
            moves = self.step()
            if not moves:
                raise RuntimeError("Deadlock: no drone can move")
            print(" ".join(moves))
        print(f"Total turns: {self.current_turn}", file=sys.stderr)
