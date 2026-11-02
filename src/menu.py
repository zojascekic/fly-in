"""Map selection menu shown in the pygame window before a simulation."""
from pathlib import Path

import pygame

BG = (24, 26, 32)
PANEL_BG = (36, 39, 48)
TEXT = (230, 230, 235)
MUTED = (150, 154, 168)
HIGHLIGHT = (255, 190, 60)
ERROR = (240, 80, 80)


class MapMenu:
    """Map selection screen that lets the user pick a map file with the
    keyboard or the mouse.

    Attributes:
        maps_dir: Folder that is searched (recursively) for map files.
        maps: Every map file found, sorted by path.
        selected: Index of the highlighted map in ``maps``.
        error: Message shown at the bottom, e.g. when a map fails to parse.
    """

    TOP = 90
    ROW_H = 30
    LEFT = 60

    def __init__(self, maps_dir: Path) -> None:
        """Initializes the menu and collects all .txt map files below
        maps_dir.

        Args:
            maps_dir: Folder that contains the map files.
        """
        self.maps_dir: Path = maps_dir
        self.maps: list[Path] = sorted(maps_dir.rglob("*.txt"))
        self.selected: int = 0
        self.error: str = ""
        self._hovered: int | None = None

    def _row_at(self, y: int) -> int | None:
        """Finds the index of the map row at screen height y.

        Args:
            y: Vertical mouse position in pixels.

        Returns:
            The row index, or None if y is not on a row.
        """
        if y < self.TOP:
            return None
        row = (y - self.TOP) // self.ROW_H
        if 0 <= row < len(self.maps):
            return row
        return None

    def _label(self, path: Path) -> str:
        """Builds a short display name such as 'hard/02_capacity_hell'.

        Args:
            path: Full path of a map file.

        Returns:
            The path relative to maps_dir without the extension.
        """
        return str(path.relative_to(self.maps_dir).with_suffix(""))

    def run(self, screen: pygame.Surface) -> Path | None:
        """Shows the menu until a map is chosen or the user quits.

        Args:
            screen: The pygame window surface to draw on.

        Returns:
            The chosen map path, or None if the user quits.
        """
        pygame.display.set_caption("Fly-in - choose a map")
        clock = pygame.time.Clock()
        font = pygame.font.Font(None, 28)
        title = pygame.font.Font(None, 44)
        small = pygame.font.Font(None, 20)
        while True:
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    return None
                if event.type == pygame.KEYDOWN and self.maps:
                    if event.key in (pygame.K_q, pygame.K_ESCAPE):
                        return None
                    if event.key == pygame.K_UP:
                        self.selected = (self.selected - 1) % len(self.maps)
                    elif event.key == pygame.K_DOWN:
                        self.selected = (self.selected + 1) % len(self.maps)
                    elif event.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
                        return self.maps[self.selected]
                elif event.type == pygame.KEYDOWN:
                    if event.key in (pygame.K_q, pygame.K_ESCAPE):
                        return None
                elif event.type == pygame.MOUSEMOTION:
                    self._hovered = self._row_at(event.pos[1])
                    if self._hovered is not None:
                        self.selected = self._hovered
                elif (event.type == pygame.MOUSEBUTTONDOWN
                        and event.button == 1):
                    row = self._row_at(event.pos[1])
                    if row is not None:
                        self.selected = row
                        return self.maps[row]
            self._draw(screen, title, font, small)
            clock.tick(30)

    def _draw(
            self,
            screen: pygame.Surface,
            title: pygame.font.Font,
            font: pygame.font.Font,
            small: pygame.font.Font,
            ) -> None:
        """Draws the title, the list of maps, hints and any error.

        Args:
            screen: The pygame window surface.
            title: Font for the heading.
            font: Font for the map names.
            small: Font for hints and errors.
        """
        width, height = screen.get_size()
        screen.fill(BG)
        screen.blit(title.render("Choose a map", True, TEXT),
                    (self.LEFT, 30))
        if not self.maps:
            message = f"No .txt maps found in {self.maps_dir}"
            screen.blit(font.render(message, True, ERROR),
                        (self.LEFT, self.TOP))
        for i, path in enumerate(self.maps):
            y = self.TOP + i * self.ROW_H
            color = TEXT
            if i == self.selected:
                pygame.draw.rect(screen, PANEL_BG,
                                 (self.LEFT - 12, y - 4,
                                  width - 2 * self.LEFT + 24, self.ROW_H - 2),
                                 border_radius=6)
                color = HIGHLIGHT
            screen.blit(font.render(self._label(path), True, color),
                        (self.LEFT, y))
        if self.error:
            screen.blit(small.render(self.error, True, ERROR),
                        (self.LEFT, height - 64))
        hint = "UP/DOWN select   ENTER or click to start   Q quit"
        screen.blit(small.render(hint, True, MUTED),
                    (self.LEFT, height - 36))
        pygame.display.flip()
