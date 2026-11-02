"""Simple pygame visualizer for the drone simulation.

The visualizer only reads the move strings returned by
``DroneSimulator.step()`` (e.g. ``D1-roof1`` or ``D2-a-roof``), so it does
not depend on how the simulator stores its drones internally.
"""
import sys
from dataclasses import dataclass
from pathlib import Path

import pygame

from models import NetworkMap, Zone, ZoneType
from simulator import DroneSimulator

ASSETS = Path(__file__).parent / "assets"

Point = tuple[float, float]

BG = (24, 26, 32)
PANEL_BG = (36, 39, 48)
TEXT = (230, 230, 235)
MUTED = (150, 154, 168)
LINK = (95, 100, 118)
RING_NORMAL = (230, 230, 235)
RING_PRIORITY = (90, 220, 130)
RING_RESTRICTED = (240, 80, 80)
RING_BLOCKED = (120, 120, 126)
DRONE_IDLE = (245, 245, 250)
DRONE_FLYING = (255, 190, 60)
DRONE_DONE = (90, 200, 120)
NODE_RADIUS = 20
DRONE_RADIUS = 9


def _lerp(a: Point, b: Point, t: float) -> Point:
    """Linearly interpolates between two points.

    Args:
        a: The start point.
        b: The end point.
        t: Fraction of the way from a to b, between 0 and 1.

    Returns:
        The interpolated point.
    """
    return (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)


@dataclass
class DroneSprite:
    """Visual state of one drone.

    Attributes:
        drone_id: The drone number (D1 -> 1).
        zone: Zone the drone is in, or is flying toward.
        origin: Screen position at the start of the current turn.
        pos: Screen position being drawn right now.
        dest: Screen position at the end of the current turn.
        flying: True while the drone is on a restricted connection.
        delivered: True once the drone reached the end zone.
    """
    drone_id: int
    zone: str
    origin: Point = (0.0, 0.0)
    pos: Point = (0.0, 0.0)
    dest: Point = (0.0, 0.0)
    flying: bool = False
    delivered: bool = False


class PygameVisualizer:
    """Animates a DroneSimulator turn by turn in a pygame window.

    Attributes:
        sim: The simulator being animated.
        map: The parsed map, used for coordinates and colors.
        start: Name of the start zone.
        end: Name of the end zone.
        turn_duration: Seconds each simulation turn takes to animate.
        total: Total number of drones.
        centers: Screen position of every zone.
        sprites: Visual state of every drone, keyed by drone ID.
        playing: True while turns advance automatically.
        step_requested: True when the user asked for a single step.
        animating: True while the current turn is being animated.
        finished: True once every drone has been delivered.
        deadlock: True if no drone could move.
        back_to_menu: True if the user pressed M to go back to the menu.
        restart: True if the user asked to restart the same map.
        progress: Animation progress of the current turn, from 0 to 1.
        last_moves: Move tokens of the last simulated turn.
        drone_img: Loaded drone image, or None to draw plain dots.
    """

    WIDTH = 1000
    HEIGHT = 700
    PANEL_H = 80
    MARGIN = 90

    def __init__(
            self,
            simulator: DroneSimulator,
            network_map: NetworkMap,
            turn_duration: float = 0.8,
            ) -> None:
        """Initializes the layout and places every drone on the start zone.

        Args:
            simulator: A freshly built simulator (no turn played yet).
            network_map: The parsed map, used for coordinates and colors.
            turn_duration: Seconds each simulation turn takes to animate.

        Raises:
            ValueError: If the map has no start or end zone.
        """
        if network_map.start_zone is None or network_map.end_zone is None:
            raise ValueError("The map has no start or end zone")
        self.sim = simulator
        self.map = network_map
        self.start: str = network_map.start_zone
        self.end: str = network_map.end_zone
        self.turn_duration = turn_duration
        self.total = len(simulator.drones)

        self.centers: dict[str, Point] = self._compute_centers()
        self.sprites: dict[int, DroneSprite] = {
            i: DroneSprite(drone_id=i, zone=self.start)
            for i in range(1, self.total + 1)
        }
        self._assign_slots()
        for sprite in self.sprites.values():
            sprite.origin = sprite.pos = sprite.dest

        self.playing = True
        self.step_requested = False
        self.animating = False
        self.finished = False
        self.deadlock = False
        self.back_to_menu = False
        self.restart = False
        self.progress = 0.0
        self.last_moves: list[str] = []
        self.drone_img: pygame.Surface | None = None

    # ------------------------------------------------------------ layout

    def _compute_centers(self) -> dict[str, Point]:
        """Maps each zone name to a screen position that fits the window.

        Returns:
            A dictionary mapping zone names to screen coordinates.
        """
        zones = list(self.map.zones_dict.values())
        min_x = min(z.x for z in zones)
        max_x = max(z.x for z in zones)
        min_y = min(z.y for z in zones)
        max_y = max(z.y for z in zones)
        avail_w = self.WIDTH - 2 * self.MARGIN
        avail_h = self.HEIGHT - self.PANEL_H - 2 * self.MARGIN
        scale = min(
            avail_w / max(max_x - min_x, 1),
            avail_h / max(max_y - min_y, 1),
            200.0,
        )
        off_x = (self.WIDTH - (max_x - min_x) * scale) / 2
        off_y = (self.HEIGHT - self.PANEL_H - (max_y - min_y) * scale) / 2
        return {
            z.name: (
                off_x + (z.x - min_x) * scale,
                off_y + (z.y - min_y) * scale,
            )
            for z in zones
        }

    def _assign_slots(self) -> None:
        """Sets the destination of every non-flying drone.

        A lone drone sits on its zone. Several drones in the same zone
        are laid out in a small grid above it so they stay visible.
        """
        groups: dict[str, list[DroneSprite]] = {}
        for sprite in self.sprites.values():
            if not sprite.flying:
                groups.setdefault(sprite.zone, []).append(sprite)
        for zone, group in groups.items():
            cx, cy = self.centers[zone]
            count = len(group)
            cols = min(count, 5)
            ordered = sorted(group, key=lambda s: s.drone_id)
            for i, sprite in enumerate(ordered):
                if count == 1:
                    sprite.dest = (cx, cy)
                else:
                    col, row = i % 5, i // 5
                    sprite.dest = (
                        cx + (col - (cols - 1) / 2) * 2 * DRONE_RADIUS,
                        cy - NODE_RADIUS - 14 - row * 2 * DRONE_RADIUS,
                    )

    # ------------------------------------------------------- simulation

    def _any_flying(self) -> bool:
        """Checks if some drone is on a restricted connection.

        Returns:
            True if at least one drone is flying, otherwise False.
        """
        return any(s.flying for s in self.sprites.values())

    def _apply_moves(self, moves: list[str]) -> None:
        """Converts this turn's move strings into sprite destinations.

        Args:
            moves: Move tokens returned by DroneSimulator.step().
        """
        for sprite in self.sprites.values():
            sprite.origin = sprite.pos
        for move in moves:
            drone_part, _, rest = move.partition("-")
            sprite = self.sprites[int(drone_part[1:])]
            names = rest.split("-")
            if len(names) == 2:
                src, dst = names
                sprite.dest = _lerp(self.centers[src], self.centers[dst], 0.5)
                sprite.zone = dst
                sprite.flying = True
            else:
                sprite.zone = names[0]
                sprite.flying = False
                sprite.delivered = names[0] == self.end
        self._assign_slots()

    def _next_turn(self) -> None:
        """Plays one simulator turn and starts animating it."""
        if not self.sim.drones:
            self.finished = True
            return
        was_flying = self._any_flying()
        moves = self.sim.step()
        if not moves and not was_flying:
            self.deadlock = True
            return
        print(" ".join(moves))
        self.last_moves = moves
        self._apply_moves(moves)
        self.progress = 0.0
        self.animating = True

    def _update(self, dt: float) -> None:
        """Advances the animation and starts the next turn when allowed.

        Args:
            dt: Seconds elapsed since the previous frame.
        """
        if self.animating:
            self.progress = min(1.0, self.progress + dt / self.turn_duration)
            t = self.progress * self.progress * (3 - 2 * self.progress)
            for sprite in self.sprites.values():
                sprite.pos = _lerp(sprite.origin, sprite.dest, t)
            if self.progress >= 1.0:
                self.animating = False
        can_advance = not (self.animating or self.finished or self.deadlock)
        if can_advance and (self.playing or self.step_requested):
            self._next_turn()
            self.step_requested = False

    # ---------------------------------------------------------- drawing

    @staticmethod
    def _parse_color(name: str | None) -> pygame.Color:
        """Converts a map color name to a soft pastel pygame color.

        Args:
            name: Color name from the zone metadata, or None.

        Returns:
            A lightened version of the color, or a gray fallback if the
            name is missing or unknown.
        """
        base = pygame.Color(120, 120, 130)
        if name is not None:
            try:
                base = pygame.Color(name)
            except ValueError:
                pass
        mix = 0.55   # 0 = original color, 1 = pure white
        return pygame.Color(
            int(base.r + (255 - base.r) * mix),
            int(base.g + (255 - base.g) * mix),
            int(base.b + (255 - base.b) * mix),
        )

    @staticmethod
    def _text(
            screen: pygame.Surface,
            font: pygame.font.Font,
            text: str,
            pos: Point,
            color: tuple[int, int, int] = TEXT,
            center: bool = False,
            ) -> None:
        """Draws a line of text at a position.

        Args:
            screen: The pygame window surface.
            font: Font used to render the text.
            text: The text to draw.
            pos: Screen position of the text.
            color: RGB color of the text. Defaults to TEXT.
            center: True to center the text on pos instead of using pos
                as the top-left corner. Defaults to False.
        """
        surface = font.render(text, True, color)
        rect = surface.get_rect()
        ipos = (int(pos[0]), int(pos[1]))
        if center:
            rect.center = ipos
        else:
            rect.topleft = ipos
        screen.blit(surface, rect)

    def _draw_links(self, screen: pygame.Surface) -> None:
        """Draws every connection; thicker lines have more capacity.

        Args:
            screen: The pygame window surface.
        """
        for conn in self.map.connections_list:
            if (conn.zone1 not in self.centers
                    or conn.zone2 not in self.centers):
                continue
            a = self.centers[conn.zone1]
            b = self.centers[conn.zone2]
            width = 2 if conn.max_link_capacity == 1 else 5
            pygame.draw.line(screen, LINK, a, b, width)

    def _draw_zone(
            self,
            screen: pygame.Surface,
            zone: Zone,
            font: pygame.font.Font,
            small: pygame.font.Font,
            ) -> None:
        """Draws one zone with its type ring, name, and tags.

        Args:
            screen: The pygame window surface.
            zone: The zone to draw.
            font: Font for the zone name.
            small: Font for the tags.
        """
        cx, cy = self.centers[zone.name]
        center = (int(cx), int(cy))
        ztype = zone.zone_type
        if ztype == ZoneType.BLOCKED:
            pygame.draw.circle(screen, (50, 50, 55), center, NODE_RADIUS)
            d = NODE_RADIUS // 2
            x, y = center
            pygame.draw.line(
                screen, RING_BLOCKED, (x - d, y - d), (x + d, y + d), 3)
            pygame.draw.line(
                screen, RING_BLOCKED, (x - d, y + d), (x + d, y - d), 3)
        else:
            x, y = center
            pygame.draw.circle(
                screen,
                (10, 10, 14),
                (x + 3, y + 4),
                NODE_RADIUS
                )
            pygame.draw.circle(
                screen, self._parse_color(zone.color), center, NODE_RADIUS)
            pygame.draw.circle(
                screen, (255, 255, 255), (x - 6, y - 6), NODE_RADIUS // 4)
            pygame.draw.circle(screen, (15, 15, 20), center, NODE_RADIUS, 3)
        ring, width = RING_NORMAL, 2
        if ztype == ZoneType.PRIORITY:
            ring, width = RING_PRIORITY, 5
        elif ztype == ZoneType.RESTRICTED:
            ring, width = RING_RESTRICTED, 5
        elif ztype == ZoneType.BLOCKED:
            ring = RING_BLOCKED
        pygame.draw.circle(screen, ring, center, NODE_RADIUS, width)

        label_y = cy + NODE_RADIUS + 12
        self._text(screen, font, zone.name, (cx, label_y), center=True)
        tags: list[str] = []
        if zone.name == self.start:
            tags.append("START")
        if zone.name == self.end:
            tags.append("END")
        if zone.max_drones > 1:
            tags.append(f"max {zone.max_drones}")
        if tags:
            self._text(
                screen, small, " ".join(tags), (cx, label_y + 14),
                MUTED, center=True)

    def _draw_drones(
            self, screen: pygame.Surface, small: pygame.font.Font) -> None:
        """Draws every drone as a numbered image or dot.

        Args:
            screen: The pygame window surface.
            small: Font for the drone numbers.
        """
        for sprite in self.sprites.values():
            color = DRONE_IDLE
            if sprite.delivered:
                color = DRONE_DONE
            elif sprite.flying:
                color = DRONE_FLYING
            center = (int(sprite.pos[0]), int(sprite.pos[1]))

            if self.drone_img is not None:
                # colored ring under the image keeps the status visible
                pygame.draw.circle(screen, color, center, DRONE_RADIUS + 2, 2)
                rect = self.drone_img.get_rect(center=center)
                screen.blit(self.drone_img, rect)
                # number next to the image so it doesn't cover the picture
                label_pos = (center[0] + DRONE_RADIUS + 4,
                             center[1] - DRONE_RADIUS)
                self._text(screen, small, str(sprite.drone_id),
                           label_pos, color)
            else:
                pygame.draw.circle(screen, color, center, DRONE_RADIUS)
                pygame.draw.circle(screen, BG, center, DRONE_RADIUS, 1)
                self._text(screen, small, str(sprite.drone_id),
                           sprite.pos, BG, center=True)

    def _draw_panel(
            self, screen: pygame.Surface, font: pygame.font.Font,
            small: pygame.font.Font) -> None:
        """Draws the status bar at the bottom of the window.

        Args:
            screen: The pygame window surface.
            font: Font for the status line.
            small: Font for the moves and hints.
        """
        top = self.HEIGHT - self.PANEL_H
        pygame.draw.rect(screen, PANEL_BG, (0, top, self.WIDTH, self.PANEL_H))
        delivered = sum(1 for s in self.sprites.values() if s.delivered)
        if self.deadlock:
            status = "DEADLOCK: no drone can move"
        elif self.finished:
            status = "Finished"
        elif self.playing:
            status = "Playing"
        else:
            status = "Paused"
        head = (f"Turn {self.sim.current_turn}   "
                f"Delivered {delivered}/{self.total}   {status}")
        self._text(screen, font, head, (16, top + 10))
        moves = " ".join(self.last_moves)
        if len(moves) > 110:
            moves = moves[:107] + "..."
        self._text(screen, small, moves, (16, top + 34), MUTED)
        hint = ("SPACE play/pause   RIGHT step   UP/DOWN speed   "
                "R reset   M menu   Q quit")
        self._text(screen, small, hint, (16, top + 56), MUTED)

    def _draw_legend(
            self, screen: pygame.Surface, small: pygame.font.Font) -> None:
        """Draws a short legend for ring colors and drone colors.

        Args:
            screen: The pygame window surface.
            small: Font for the legend lines.
        """
        lines = [
            ("red ring: restricted (2 turns)", RING_RESTRICTED),
            ("green ring: priority", RING_PRIORITY),
            ("X: blocked", RING_BLOCKED),
            ("amber drone: in flight", DRONE_FLYING),
            ("green drone: delivered", DRONE_DONE),
        ]
        for i, (text, color) in enumerate(lines):
            self._text(screen, small, text, (16, 12 + i * 16), color)

    # ------------------------------------------------------------- loop

    def _handle_key(self, key: int) -> bool:
        """Handles a key press.

        Args:
            key: The pygame key code that was pressed.

        Returns:
            False when the window loop should stop (quit or back to menu).
        """
        if key in (pygame.K_q, pygame.K_ESCAPE):
            return False
        if key == pygame.K_m:
            self.back_to_menu = True
            return False
        if key == pygame.K_r:
            self.restart = True
            return False
        if key == pygame.K_SPACE:
            self.playing = not self.playing
        elif key == pygame.K_RIGHT:
            self.playing = False
            self.step_requested = True
        elif key == pygame.K_UP:
            self.turn_duration = max(0.1, self.turn_duration * 0.8)
        elif key == pygame.K_DOWN:
            self.turn_duration = min(3.0, self.turn_duration * 1.25)
        return True

    def _load_image(self, name: str, size: int) -> pygame.Surface | None:
        """Loads and scales an image from the assets folder.

        Args:
            name: File name of the image inside the assets folder.
            size: Width and height in pixels to scale the image to.

        Returns:
            The scaled image, or None if it cannot be loaded.
        """
        try:
            img = pygame.image.load(str(ASSETS / name)).convert_alpha()
        except (pygame.error, FileNotFoundError):
            return None
        return pygame.transform.smoothscale(img, (size, size))

    def run(self, screen: pygame.Surface) -> bool:
        """Animates the simulation until the user leaves.

        pygame must already be initialised; the caller owns the window.

        Args:
            screen: The pygame window surface to draw on.

        Returns:
            True if the user pressed M to go back to the map menu or
            pressed R to restart (see ``restart``), False if they quit.
        """
        pygame.display.set_caption("Fly-in drone simulation")
        self.drone_img = self._load_image("drone.png", DRONE_RADIUS * 3)
        clock = pygame.time.Clock()
        font = pygame.font.Font(None, 22)
        small = pygame.font.Font(None, 17)
        zones = list(self.map.zones_dict.values())

        running = True
        while running:
            dt = clock.tick(60) / 1000.0
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    running = False
                elif event.type == pygame.KEYDOWN:
                    running = self._handle_key(event.key)
            self._update(dt)

            screen.fill(BG)
            self._draw_links(screen)
            for zone in zones:
                self._draw_zone(screen, zone, font, small)
            self._draw_drones(screen, small)
            self._draw_legend(screen, small)
            self._draw_panel(screen, font, small)
            pygame.display.flip()

        print(f"Total turns: {self.sim.current_turn}", file=sys.stderr)
        return self.back_to_menu or self.restart
