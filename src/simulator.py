from filter import GraphFilter


class DroneSimulator:
    def __init__(self, solution_plan: dict, graph: GraphFilter) -> None:
        self.solution_plan: dict = solution_plan
        self.graph: GraphFilter = graph
        self.current_turn: int = 0
        self.drones: list[dict] = []
        self.completed_drones: list[dict] = []

        drone_id_counter = 0
        distribution = solution_plan.get("distribution", {})

    # def step(self) -> None:
    # def run(self) -> int:
    # def _resolve_movements(self) -> None: