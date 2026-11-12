*This project has been created as part of the 42 curriculum by zscekic.*

# Fly-in

## Description

Fly-in is a drone routing simulator written in Python. Its goal is to move a
fleet of drones from a start zone to an end zone through a network of
connected zones in **as few simulation turns as possible**, while respecting
every movement and capacity rule.

The program:

- **parses** a map file that describes the drones, the zones (with
  coordinates, type, color and capacity) and the connections between them,
- **filters** the graph (removes blocked zones and checks that the end zone
  can be reached),
- **finds** several good paths and **distributes** the drones across them,
- **simulates** the flight turn by turn, enforcing zone and connection
  capacities, and prints every turn in the required output format,
- **visualizes** the simulation in a pygame window with a map menu.

Zone types:

| Type         | Cost to enter | Meaning                                           |
|--------------|---------------|---------------------------------------------------|
| `normal`     | 1 turn        | Default zone                                      |
| `priority`   | 1 turn        | Preferred by the pathfinder                       |
| `restricted` | 2 turns       | The drone spends one turn on the connection first |
| `blocked`    | —             | Cannot be entered; removed before pathfinding     |

The project is fully object-oriented, type-hinted, and passes `flake8` and
`mypy --strict`. No graph library (networkx, graphlib, …) is used.

## Instructions

### Requirements

- Python 3.10 or later
- `pygame` (graphical mode), `flake8` and `mypy` (linting), all listed in
  `requirements.txt`

### Installation

```bash
make install        # creates .venv and installs requirements.txt
```

### Maps

Map files are **not included** in the repository. Before running, put them in
`src/maps/`. Subfolders are fine, for example:

```text
src/maps/
├── easy/01_linear_path.txt
├── medium/02_circular_loop.txt
└── hard/02_capacity_hell.txt
```

The GUI menu lists every `.txt` file found anywhere under `src/maps/`. A map
stored somewhere else can still be run by passing its path directly (see
below).

### Running

```bash
make run                                   # opens the GUI map menu (maps from src/maps/)
make cli MAP=src/maps/hard/02_capacity_hell.txt   # terminal output only
make debug MAP=src/maps/easy/01_linear_path.txt   # run under pdb
```

Or directly:

```bash
python3 src/main.py                        # GUI with the map menu
python3 src/main.py <map_file> --gui       # GUI directly on one map
python3 src/main.py <map_file>             # terminal output only
```

### Other Makefile rules

```bash
make lint           # flake8 + mypy with the mandatory flags
make lint-strict    # flake8 + mypy --strict
make clean          # removes __pycache__, .mypy_cache, *.pyc
```

### Map file format

```text
nb_drones: 5

start_hub: hub 0 0 [color=green]
end_hub: goal 10 10 [color=yellow]
hub: roof1 3 4 [zone=restricted color=red]
hub: corridorA 4 3 [zone=priority color=green max_drones=2]
hub: obstacleX 5 5 [zone=blocked color=gray]
connection: hub-roof1
connection: hub-corridorA
connection: corridorA-goal [max_link_capacity=2]
# comments start with '#'
```

Any invalid line stops the program with a clear message containing the line
number and the cause, for example:

```text
Error: [Line 5] Parsing Error: Invalid zone type 'lava' (Line: 'hub: b 1 2 [zone=lava]')
```

### Output format

One line per turn, listing every drone that moved during that turn. Drones
that did not move are omitted. A drone on its way to a restricted zone is
shown on the connection (`D<ID>-<from>-<to>`) and then in the zone on the
next turn.

The total number of turns is printed to stderr (`Total turns: 4`), so stdout
contains only the moves.

### Example input and output

**Example 1: two paths** (`src/maps/easy/02_simple_fork.txt`)

```text
nb_drones: 4

start_hub: start 0 0 [color=green]
hub: junction 1 0 [color=yellow max_drones=2]
hub: path_a 2 1 [color=blue]
hub: path_b 2 -1 [color=blue]
end_hub: goal 3 0 [color=red]

connection: start-junction [max_link_capacity=2]
connection: junction-path_a
connection: junction-path_b
connection: path_a-goal
connection: path_b-goal
```

```text
$ make cli MAP=src/maps/easy/02_simple_fork.txt
D1-junction D2-junction
D1-path_a D2-path_b D3-junction D4-junction
D1-goal D2-goal D3-path_a D4-path_b
D3-goal D4-goal
Total turns: 4
```

The fleet is split over both branches (`path_a` and `path_b`), and the
junction (capacity 2) is refilled in the same turn it is emptied. 4 turns is
the optimum.

**Example 2: queueing for a restricted zone**

```text
nb_drones: 2
start_hub: s 0 0
hub: rz 1 0 [zone=restricted max_drones=2]
end_hub: g 2 0
connection: s-rz
connection: rz-g
```

```text
D1-s-rz
D1-rz D2-s-rz
D1-g D2-rz
D2-g
```

`D1` spends turn 1 on the connection and lands in `rz` on turn 2. Landing
frees the connection on that same turn, so `D2` starts its own crossing on
turn 2. This is the example given in the subject.

## Algorithm and implementation strategy

The pipeline is split into small classes, each with one responsibility:

| Module          | Class            | Role                                                   |
|-----------------|------------------|--------------------------------------------------------|
| `parser.py`     | `MapParser`      | Reads and validates the map file line by line          |
| `models.py`     | `Zone`, `Connection`, `Drone`, `Path`, `NetworkMap` | Data model |
| `filter.py`     | `GraphFilter`    | Removes blocked zones, builds adjacency, BFS check     |
| `solver.py`     | `Solver`         | Finds candidate paths and splits the fleet             |
| `simulator.py`  | `DroneSimulator` | Plays the turns and enforces capacities                |
| `visualizer.py` | `PygameVisualizer` | Animates the simulation                              |
| `menu.py`       | `MapMenu`        | Map selection screen                                   |

### 1. Parsing (`MapParser`)

The file is opened with a context manager and read line by line. Comments and
blank lines are skipped. Each line is matched on its prefix
(`nb_drones:`, `start_hub:`, `end_hub:`, `hub:`, `connection:`) and
validated: positive drone count on the first line, exactly one start and one
end, unique zone names without dashes, integer coordinates, known zone types,
positive capacities, known metadata keys, connections only between already
defined zones, no duplicate (`a-b` / `b-a`) or self connections. Every error
raises a `MapParsingError` with the line number. `max_drones` on the start
and end hubs is ignored, as the subject requires: those two zones have no
capacity limit.

### 2. Graph filtering (`GraphFilter`)

Blocked zones and every connection touching them are removed, then an
adjacency list is built. A breadth-first search checks that the end zone is
still reachable from the start; if not, the program stops with a clear error
instead of looping forever.

### 3. Finding candidate paths (`Solver`)

The solver runs **Dijkstra's algorithm** (with `heapq`) where the cost of an
edge is the cost of entering the destination zone:

- `normal` → 1, `restricted` → 2, `priority` → 0.99 (slightly cheaper, so
  priority zones win ties without making a longer route look shorter).

To get **several different routes**, Dijkstra is run up to 10 times. After
each run, every edge of the path that was just found receives a penalty of
+10. The next search therefore prefers unused edges, which gives disjoint
paths when they exist and only overlapping paths when the graph forces it.
Duplicate paths are discarded.

The penalties are only used to *find* other routes. Afterwards each path
stores its **real cost** (the sum of its zone costs without penalties), so
the fleet distribution compares paths by their true length.

For every path the solver also computes its **bottleneck**: the smallest
capacity among its intermediate zones (`max_drones`) and its connections
(`max_link_capacity`). This is how many drones the path can push through per
turn.

### 4. Distributing the fleet

Drones are assigned one by one, greedily, to the path with the lowest
estimated arrival time:

```text
estimated_time(path) = path.cost + drones_already_on_path // path.bottleneck
```

A short path gets drones until its queue makes it slower than a longer
alternative, and then the next drones go to the alternative. This balances
the load across paths and minimizes the turn of the last drone to arrive.

Drone IDs are then handed out **round-robin** over the chosen paths
(`D1` → path A, `D2` → path B, `D3` → path A, ...), so the first drones to
leave take different paths instead of queueing behind each other.

### 5. Turn-by-turn simulation (`DroneSimulator`)

Each turn:

1. Zone occupancy and connection usage are counted.
2. Drones that are in flight toward a restricted zone **land first**. Landing
   **frees their connection for this same turn**, so another drone can start
   crossing it right away.
3. Drones that **promised** last turn to leave a restricted zone move next
   (see below), then the other drones, **closest to the end first**, so that
   the drones in front leave first and free capacity for the drones behind
   them in the same turn.
4. A drone moves only if the connection and the next zone still have free
   capacity (the end zone has unlimited capacity). Otherwise it waits
   (strategic waiting), which prevents collisions and deadlocks.
5. Entering a restricted zone puts the drone on the connection for one turn
   (`D1-a-roof`); it lands on the next turn (`D1-roof`).
6. Drones that reached the end zone are delivered and no longer tracked.

**Taking off toward a restricted zone.** A drone on the connection *must*
land on the next turn; it can never wait there. So before taking off, the
simulator checks that the restricted zone will have room **next turn**:

- Drones already flying toward the zone count as occupying it.
- Drones inside the zone that have **promised to leave** next turn do not
  count.
- If the zone is still full, the simulator looks for a drone inside it that
  has already finished its move this turn and whose next step is certain:
  either the end zone, or a non-restricted zone that has a free place right
  now. That place is **reserved** (counted as occupied, so no other drone
  can take it), the drone is marked as promised, and it moves first next
  turn.

This lets drones go through a restricted zone at **one drone per turn**
instead of one every two turns, without ever breaking a capacity rule.

If no drone can move and none is in flight, a deadlock is reported instead of
looping forever.

### Complexity and memory

With `V` zones, `E` connections, `D` drones, `P ≤ 10` candidate paths and
`T` turns:

- Parsing and filtering: `O(V + E)`.
- Path search: `P` Dijkstra runs, `O(P · (V + E) log V)`.
- Fleet distribution: `O(D · P)`.
- Simulation: `O(T · D log D)`, because the drones are sorted every turn.
  When a restricted zone is full, looking for a drone that can promise to
  leave scans the drone list, so the worst case is `O(T · D²)`. In practice
  the scan stops at the first match.

Paths are computed **once** before the simulation and then reused. Nothing is
recalculated during the turns. Memory is `O(V + E + P·V + D)`: the graph,
the candidate paths, and one small object per drone that holds a reference to
its path.

### Results on the provided maps

All results were checked with an independent validator for movement,
occupancy and capacity rules. The subject requires at most
1.25 × optimum on every easy, medium and hard map.

| Map                             | Drones | Optimum | Limit (×1.25) | Turns |
|---------------------------------|-------:|--------:|--------------:|------:|
| easy/01_linear_path             | 2      | 4       | 5             | **4** |
| easy/02_simple_fork             | 4      | 4       | 5             | **4** |
| easy/03_basic_capacity          | 4      | 4       | 5             | **4** |
| medium/01_dead_end_trap         | 5      | 8       | 10            | **8** |
| medium/02_circular_loop         | 6      | 10      | 12.5          | **10** |
| medium/03_priority_puzzle       | 5      | 6       | 7.5           | **6** |
| hard/01_maze_nightmare          | 8      | 13      | 16.25         | **13** |
| hard/02_capacity_hell           | 12     | 16      | 20            | **16** |
| hard/03_ultimate_challenge      | 15     | 26      | 32.5          | 28    |
| challenger/the_impossible_dream | 25     | 43      | optional      | 51    |

8 of the 9 required maps reach the exact optimum, and all 9 are within the
limit.

## Visual representation

Running `make run` opens a pygame window.

**Map menu**: every `.txt` map under `src/maps` is listed. Use UP/DOWN or the
mouse to select a map and ENTER or a click to start it. If a map fails to
parse, the error is shown at the bottom of the menu and the program keeps
running.

**Simulation view**:

- Zones are drawn at their map coordinates, scaled to fit the window, and
  filled with the map's `color`. Unknown or missing colors fall back to gray.
- The ring around each zone shows its type: **green** = priority,
  **red** = restricted, **X** = blocked. Labels show `START`, `END` and
  `max N` capacities.
- Connections with a capacity greater than 1 are drawn thicker.
- Drones are numbered and animated smoothly between zones. A drone is
  **white** when waiting, **amber** while in flight toward a restricted zone
  (it stops in the middle of the connection), and **green** once delivered.
  Several drones in the same zone are laid out in a small grid so each one
  stays visible.
- A status bar shows the current turn, delivered count
  (`Delivered 7/12`), state (Playing / Paused / Finished / Deadlock) and the
  moves of the last turn in the official output format.

**Controls**

| Key         | Action                                  |
|-------------|-----------------------------------------|
| SPACE       | Play / pause                            |
| RIGHT       | Advance a single turn                   |
| UP / DOWN   | Speed up / slow down the animation      |
| R           | Restart the simulation on the same map  |
| M           | Back to the map menu                    |
| Q / ESC     | Quit                                    |

These features make the simulation easier to follow. Bottlenecks show up as
drones queuing in front of a zone. Restricted zones are visibly slower,
because drones pause halfway along the connection. Stepping one turn at a time
lets you compare the window with the printed output line by line.

## Resources

- E. W. Dijkstra, *A note on two problems in connexion with graphs*,
  Numerische Mathematik 1, 1959. The original shortest-path algorithm.
- [Dijkstra's algorithm (Wikipedia)](https://en.wikipedia.org/wiki/Dijkstra%27s_algorithm)
- [Breadth-first search (Wikipedia)](https://en.wikipedia.org/wiki/Breadth-first_search)
- [Python `heapq` documentation](https://docs.python.org/3/library/heapq.html)
- [Python `collections.deque` documentation](https://docs.python.org/3/library/collections.html#collections.deque)
- [Python `dataclasses` documentation](https://docs.python.org/3/library/dataclasses.html)
- [pygame documentation](https://www.pygame.org/docs/)
- [mypy documentation](https://mypy.readthedocs.io/) and
  [flake8 documentation](https://flake8.pycqa.org/)

### AI usage

I used Claude (Anthropic) as an assistant. I designed and wrote the
parser, solver, simulator and visualizer myself. I reviewed, tested and can
explain every change that AI suggested before keeping it.

AI was used for:

- **Review against the subject:** checking the project against the subject's
  requirements and producing a submission checklist (Makefile rules, linting,
  `.gitignore`, files that should not be tracked in git).
- **Testing:** writing invalid map files to test the parser's error handling,
  and a separate script that replays the program's output and checks every
  movement, occupancy and capacity rule. These are test tools only and are
  not part of the repository.
- **Visualizer:** adding the `R` key that restarts the simulation on the same
  map (`visualizer.py`, `main.py`).
- **Algorithm analysis:** comparing turn counts with and without splitting
  drones across overlapping paths.
- **Update to subject v3.0:** comparing the new subject with the old one,
  and implementing the changes in `simulator.py` (restricted connections
  freed on the landing turn, the "promise to leave" check, round-robin drone
  IDs), `solver.py` (real path cost), `parser.py` (`max_drones` ignored on
  start/end) and `main.py` (clearer unsolvable-map message). Each change is
  documented with old code, new code and an explanation in a separate
  changelog that I studied before the evaluation.
- **Documentation:** writing this README from the subject and the code, and
  a study guide explaining `simulator.py` and `visualizer.py` to prepare for
  the evaluation.
<!-- TODO before submitting: add any other ways you used AI earlier in the
     project. Then delete this comment. -->
