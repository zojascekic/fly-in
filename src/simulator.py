from filter import GraphFilter
from models import ZoneType, DroneStatus, Drone
from typing import Any
import sys


class DroneSimulator:
    def __init__(
            self,
            solution_plan: dict[str, Any],
            graph: GraphFilter,
            end_zone: str
            ) -> None:
        self.solution_plan: dict[str, Any] = solution_plan
        self.graph: GraphFilter = graph
        self._end: str = end_zone
        self.current_turn: int = 0
        self.drones: list[Drone] = []
        self.completed_drones: list[Drone] = []
        self.last_occupancy: dict[str, int] = {}
        self.last_link_use: dict[frozenset[str], int] = {}

        distribution = solution_plan.get("distribution", {})
        drone_id_counter = 1

        for path, count in distribution.items():
            for _ in range(count):
                self.drones.append(Drone(id=drone_id_counter, path=path))
                drone_id_counter += 1

    def _snapshot_usage(self
                        ) -> tuple[dict[str, int], dict[frozenset[str], int]]:
        occupancy: dict[str, int] = {}
        link_use: dict[frozenset[str], int] = {}
        for drone in self.drones:
            zone = drone.occupied_zone
            occupancy[zone] = occupancy.get(zone, 0) + 1
            if drone.link is not None:
                link_use[drone.link] = link_use.get(drone.link, 0) + 1
        return occupancy, link_use

    # def _land_flying(self, moves: list[str]) -> set[int]:
    #     landed: set[int] = set()
    #     for drone in self.drones:
    #         if drone["status"] == DroneStatus.IN_TRANSIT:
    #             drone["current_zone"] = drone["target"]
    #             drone["status"] = DroneStatus.ACTIVE
    #             landed.add(drone["id"])
    #             moves.append(f"D{drone['id']}-{drone['current_zone']}")
    #     return landed

    def _can_enter(
            self,
            curr: str,
            next: str,
            occupancy: dict[str, int],
            link_use: dict[frozenset[str], int]
            ) -> bool:
        link = frozenset((curr, next))
        if link_use.get(link, 0) >= self.graph.get_link_capacity(curr, next):
            return False
        if next == self._end:
            return True
        return occupancy.get(next, 0) < self.graph.get_zone_capacity(next)

    def _try_move(
            self,
            drone: Drone,
            occupancy: dict[str, int],
            link_use: dict[frozenset[str], int],
            moves: list[str],
            ) -> str | None:
        if not drone.has_next:
            return None
        curr, next = drone.current_zone, drone.next_zone
        if not self._can_enter(curr, next, occupancy, link_use):
            drone.wait()
            return None
        link = frozenset((curr, next))
        occupancy[curr] -= 1
        occupancy[next] = occupancy.get(next, 0) + 1
        link_use[link] = link_use.get(link, 0) + 1
        restricted = self.graph.get_zone_type(next) == ZoneType.RESTRICTED
        return drone.depart(restricted)

    def _retire_finished_drones(self) -> None:
        """Move drones sitting in the end zone to completed."""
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
        moves: list[tuple[int, str]] = []
        occupancy, link_use = self._snapshot_usage()
        landed: set[int] = set()
        
        for drone in self.drones:
            self._try_move(drone, occupancy, link_use, moves)

        self._retire_finished_drones()
        self.current_turn += 1
        return moves

    def run(self) -> None:
        """Run turns until every drone is delivered.

        Raises:
            RuntimeError: If no drone can move and none is in flight.
        """
        while self.drones:
            moves = self.step()
            in_flight = any(
                d["status"] == DroneStatus.IN_TRANSIT for d in self.drones
            )
            if not moves and not in_flight:
                raise RuntimeError("Deadlock: no drone can move")
            print(" ".join(moves))
        print(f"Total turns: {self.current_turn}", file=sys.stderr)
