from filter import GraphFilter
from models import ZoneType
from enum import Enum
from typing import Any
import sys


class DroneStatus(str, Enum):
    ACTIVE = "ACTIVE"
    WAITING = "WAITING"
    IN_TRANSIT = "IN_TRANSIT"
    COMPLETED = "COMPLETED"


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
        self.drones: list[dict[str, Any]] = []
        self.completed_drones: list[dict[str, Any]] = []

        distribution = solution_plan.get("distribution", {})

        drone_id_counter = 1

        for path, count in distribution.items():
            for _ in range(count):
                drone_state = {
                    "id": drone_id_counter,
                    "path": path,
                    "node_index": 0,
                    "current_zone": path.nodes[0],
                    "status": DroneStatus.ACTIVE,
                    "target": None,
                    "link": None
                }
                self.drones.append(drone_state)
                drone_id_counter += 1

    def _snapshot_usage(self
                        ) -> tuple[dict[str, int], dict[frozenset[str], int]]:
        occupancy: dict[str, int] = {}
        link_use: dict[frozenset[str], int] = {}
        for drone in self.drones:
            if drone["status"] == DroneStatus.IN_TRANSIT:
                zone = drone["target"]
                link_use[drone["link"]] = link_use.get(drone["link"], 0) + 1
            else:
                zone = drone["current_zone"]
            occupancy[zone] = occupancy.get(zone, 0) + 1
        return occupancy, link_use

    def _land_flying(self, moves: list[str]) -> set[int]:
        landed: set[int] = set()
        for drone in self.drones:
            if drone["status"] == DroneStatus.IN_TRANSIT:
                drone["current_zone"] = drone["target"]
                drone["status"] = DroneStatus.ACTIVE
                landed.add(drone["id"])
                moves.append(f"D{drone['id']}-{drone['current_zone']}")
        return landed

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
            drone: dict[str, Any],
            occupancy: dict[str, int],
            link_use: dict[frozenset[str], int],
            moves: list[str],
            ) -> None:
        """Move one drone a step along its path, or make it wait."""
        nodes = drone["path"].nodes
        if drone["node_index"] + 1 >= len(nodes):
            return

        cur = nodes[drone["node_index"]]
        nxt = nodes[drone["node_index"] + 1]

        if not self._can_enter(cur, nxt, occupancy, link_use):
            drone["status"] = DroneStatus.WAITING
            return

        link = frozenset((cur, nxt))
        occupancy[cur] -= 1
        occupancy[nxt] = occupancy.get(nxt, 0) + 1
        link_use[link] = link_use.get(link, 0) + 1
        drone["node_index"] += 1

        if self.graph.get_zone_type(nxt) == ZoneType.RESTRICTED:
            drone["status"] = DroneStatus.IN_TRANSIT
            drone["target"] = nxt
            drone["link"] = link
            moves.append(f"D{drone['id']}-{cur}-{nxt}")
        else:
            drone["status"] = DroneStatus.ACTIVE
            drone["current_zone"] = nxt
            moves.append(f"D{drone['id']}-{nxt}")

    def _retire_finished_drones(self) -> None:
        """Move drones sitting in the end zone to completed."""
        still_flying: list[dict[str, Any]] = []
        for d in self.drones:
            done = (d["current_zone"] == self._end
                    and d["status"] != DroneStatus.IN_TRANSIT)
            if done:
                d["status"] = DroneStatus.COMPLETED
                self.completed_drones.append(d)
            else:
                still_flying.append(d)
        self.drones = still_flying

    def step(self) -> list[str]:
        moves: list[str] = []
        occupancy, link_use = self._snapshot_usage()
        landed = self._land_flying(moves)
        movers = sorted(
            (d for d in self.drones if d["id"] not in landed),
            key=lambda d: d["node_index"],
            reverse=True
        )
        for drone in movers:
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
        # out_str = []
        # remaining_drones = []

        # for drone in self.drones:
        #     assigned_path = drone["path"]

        #     if drone["status"] == DroneStatus.IN_TRANSIT:
        #         drone["transit_turns_remaining"] -= 1
        #         out_str.append(f"D{drone['id']}-{drone['current_zone']}")
        #         if drone["transit_turns_remaining"] <= 0:
        #             drone["status"] = DroneStatus.ACTIVE
        #             curr_zone = assigned_path.nodes[drone["node_index"]]
        #             drone["current_zone"] = curr_zone.name

        #     elif (drone["status"] == DroneStatus.ACTIVE
        #             or drone["status"] == DroneStatus.WAITING):
        #         if drone["node_index"] + 1 >= len(assigned_path.nodes):
        #             pass
        #         else:
        #             increment = assigned_path.nodes[drone["node_index"] + 1]
        #             next_dest = increment
        #             is_start_end = (next_dest == assigned_path.nodes[0]
        #                             or next_dest == assigned_path.nodes[-1])

        #             if not is_start_end:
        #                 max_allowed_for_dest = next_dest.max_drones
        #                 count_drones = 0
        #                 for drone2 in self.drones:
        #                     if drone2["current_zone"] == next_dest.name:
        #                         count_drones += 1
        #                 if count_drones >= max_allowed_for_dest:
        #                     drone["status"] = DroneStatus.WAITING
        #                     remaining_drones.append(drone)
        #                     continue

        #             leaving_node = assigned_path.nodes[drone["node_index"]]
        #             drone["node_index"] += 1

        #             if next_dest.type == ZoneType.RESTRICTED:
        #                 drone["status"] = DroneStatus.IN_TRANSIT
        #                 drone["transit_turns_remaining"] = 2
        #                 connection_name = (f"{leaving_node.name}-"
        #                                    f"{next_dest.name}")
        #                 drone["current_zone"] = connection_name
        #                 out_str.append(f"D{drone['id']}-{connection_name}")
        #             else:
        #                 drone["status"] = DroneStatus.ACTIVE
        #                 drone["current_zone"] = next_dest
        #                 out_str.append(f"D{drone['id']}-{next_dest.name}")

        #     if drone["node_index"] >= len(drone["path"].nodes) - 1:
        #         drone["status"] = DroneStatus.COMPLETED
        #         out_str.append(f"D{drone['id']}-goal")
        #         self.completed_drones.append(drone)
        #     else:
        #         if (drone not in remaining_drones
        #                 and drone["status"] != DroneStatus.COMPLETED):
        #             remaining_drones.append(drone)
        # self.drones = remaining_drones
        # self.current_turn += 1
        # return out_str

        # def run(self, max_turns: int = 500) -> None:
        #     print(f"Starting Drone Simulation
        # with {len(self.drones)} drones...")
        #     while self.drones:
        #         turn_outputs = self.step()

        #         if turn_outputs:
        #             print(" ".join(turn_outputs))
        #     print(f"All drones completed! Simulation "
        #           f"finished in {self.current_turn} turns.")
