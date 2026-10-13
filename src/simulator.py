from filter import GraphFilter
from models import ZoneType
from enum import Enum
from typing import Any


class DroneStatus(str, Enum):
    ACTIVE = "ACTIVE"
    WAITING = "WAITING"
    IN_TRANSIT = "IN_TRANSIT"
    COMPLETED = "COMPLETED"


class DroneSimulator:
    def __init__(
            self,
            solution_plan: dict[str, Any],
            graph: GraphFilter
            ) -> None:
        self.solution_plan: dict[str, Any] = solution_plan
        self.graph: GraphFilter = graph
        self.current_turn: int = 0
        self.drones: list[dict[str, Any]] = []
        self.completed_drones: list[dict[str, Any]] = []

        drone_id_counter = 0
        distribution = solution_plan.get("distribution", {})

        for path, count in distribution.items():
            for _ in range(count):
                drone_state = {
                    "id": drone_id_counter,
                    "path": path,
                    "node_index": 0,
                    "current_zone": path.nodes[0],
                    "status": DroneStatus.ACTIVE,
                    "transit_turns_remaining": 0
                }
                self.drones.append(drone_state)
                drone_id_counter += 1

    def step(self) -> None:
        remaining_drones = []

        for drone in self.drones:
            assigned_path = drone["path"]
            if drone["status"] == DroneStatus.IN_TRANSIT:
                drone["transit_turns_remaining"] -= 1
                if drone["transit_turns_remaining"] <= 0:
                    drone["status"] = DroneStatus.ACTIVE

            elif (drone["status"] == DroneStatus.ACTIVE
                    or drone["status"] == DroneStatus.WAITING):
                if drone["node_index"] + 1 >= len(assigned_path.nodes):
                    pass
                else:
                    increment = assigned_path.nodes[drone["node_index"] + 1]
                    next_dest = increment
                    is_start_end = (next_dest == assigned_path.nodes[0]
                                    or next_dest == assigned_path.nodes[-1])

                    if not is_start_end:
                        max_allowed_for_dest = next_dest.max_drones
                        count_drones = 0
                        for drone2 in self.drones:
                            if drone2["current_zone"] == next_dest.name:
                                count_drones += 1
                        if count_drones >= max_allowed_for_dest:
                            drone["status"] = DroneStatus.WAITING
                            remaining_drones.append(drone)
                            continue

                    drone["node_index"] += 1
                    drone["current_zone"] = next_dest

                    if next_dest.type == ZoneType.RESTRICTED:
                        drone["status"] = DroneStatus.IN_TRANSIT
                        drone["transit_turns_remaining"] = 2
                    else:
                        drone["status"] = DroneStatus.ACTIVE

            if drone["node_index"] >= len(drone["path"].nodes) - 1:
                drone["status"] = DroneStatus.COMPLETED
                self.completed_drones.append(drone)
            else:
                if (drone not in remaining_drones
                        and drone["status"] != DroneStatus.COMPLETED):
                    remaining_drones.append(drone)
        self.drones = remaining_drones
        self.current_turn += 1

    def run(self, max_turns: int = 500) -> None:
        print(f"Starting Drone Simulation with {len(self.drones)} drones...")
        while self.drones and self.current_turn < max_turns:
            print(f"\n--- Turn {self.current_turn} ---")
            self.step()
            for drone in self.drones:
                print(f"  - Drone {drone.get('id', 'N/A')}: Node Index {drone['node_index']}, Status {drone['status']}")
        if not self.drones:
            print(f"\nSimulation completed successfully in {self.current_turn} turns!")
            print(f"Total deliveries completed: {len(self.completed_drones)}")
        else:
            print(f"\nSimulation halted: Reached max turn limit ({max_turns}).")
            print(f"Completed: {len(self.completed_drones)} | Still Active/Waiting: {len(self.drones)}")
    # def _resolve_movements(self) -> None:
