"""Goal model and GoalView / Connection UI."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from uuid import uuid4

import flet as ft
import flet.canvas as cv

from .components import InlineEditText
from .constants import GOAL_NODE_HEIGHT, GOAL_NODE_WIDTH


@dataclass(eq=False)
class Goal:
    """Goal is the model for the goal.

    Goals are compared by identity: two goals may have the same content.
    """

    name: str = ""
    description: str = ""
    is_done: bool = False
    priority: float = 0.0
    parent_goals: Goal | None = None
    child_goals: list[Goal] = field(default_factory=list)
    view: GoalView | None = None
    collapsed: bool = False
    # Goals to achieve before this one, on top of its own subgoals
    blocked_by: list[Goal] = field(default_factory=list)
    id: str = field(default_factory=lambda: uuid4().hex)

    def count_descendants(self) -> int:
        """Return how many goals are below this one, at any depth."""
        return sum(1 + child.count_descendants() for child in self.child_goals)

    def next_child_name(self) -> str:
        """Return a default name that no direct subgoal uses yet."""
        used = {child.name for child in self.child_goals}
        n = len(self.child_goals)
        while f"{self.name}.{n}" in used:
            n += 1
        return f"{self.name}.{n}"

    def update_priority(self, new_priority: float) -> None:
        """Update the priority of the goal."""
        self.priority = new_priority

    def mark_as_done(self) -> None:
        """Mark the goal as done."""
        self.is_done = True

    def update_description(self, new_description: str) -> None:
        """Update the description of the goal."""
        self.description = new_description


class GoalView(ft.GestureDetector):
    """GoalView is the view for the goal."""

    def __init__(
        self,
        goal: Goal,
        x: int,
        y: int,
        on_delete: Callable[[GoalView], None],
        on_add_subgoal: Callable[[Goal], None],
        on_edit: Callable[[Goal], None],
        on_done_changed: Callable[[Goal, bool], None],
        on_goal_changed: Callable[[], None],
        color: str = ft.Colors.AMBER,
    ):
        super().__init__()
        self.goal = goal
        self.on_delete = on_delete
        self.on_add_subgoal = on_add_subgoal
        self.on_done_changed = on_done_changed
        self.on_goal_changed = on_goal_changed

        self.left = x
        self.top = y
        self.on_tap = lambda _: None

        self.checkbox = ft.Checkbox(
            fill_color=color,
            shape=ft.CircleBorder(),
            on_change=self.handle_check,
        )

        def _on_name_save(new_name: str) -> None:
            goal.name = new_name
            self.on_goal_changed()

        self.inline_label = InlineEditText(
            value=goal.name,
            on_save=_on_name_save,
            text_size=14,
            weight="bold",
            text_align=ft.TextAlign.CENTER,
        )

        self.text_container = ft.Container(
            content=self.inline_label,
            alignment=ft.Alignment.CENTER,
            expand=True,
        )

        self.progress_text = ft.Text(size=12, weight=ft.FontWeight.BOLD)
        # The main goal cannot be blocked: it already waits for all the others
        is_root = goal.parent_goals is None
        self.edit_button = ft.IconButton(
            icon_size=18,
            width=32,
            height=32,
            padding=0,
            visible=not is_root,
            on_click=lambda _: on_edit(self.goal),
        )

        self.main_container = ft.Container(
            content=ft.Row(
                controls=[
                    self.checkbox,
                    self.text_container,
                    self.progress_text,
                    self.edit_button,
                    ft.IconButton(
                        icon=ft.Icons.DELETE_OUTLINE,
                        icon_size=18,
                        width=32,
                        height=32,
                        padding=0,
                        # The main goal is the root of the graph: it always stays
                        visible=not is_root,
                        on_click=lambda _: self.on_delete(self),
                    ),
                ],
                spacing=2,
            ),
            width=GOAL_NODE_WIDTH,
            height=GOAL_NODE_HEIGHT,
            bgcolor=color,
            padding=ft.Padding.only(left=5, right=10),
            border=ft.Border.all(2, ft.Colors.BLACK_38),
            border_radius=30,
            expand=True,
        )

        self.content = ft.Row(
            controls=[
                self.main_container,
                ft.IconButton(
                    icon=ft.Icons.ADD_CIRCLE_OUTLINE,
                    on_click=lambda _: self.on_add_subgoal(self.goal),
                ),
            ],
            tight=True,
        )

    def handle_check(self, e: ft.ControlEvent) -> None:
        """Handle the check event."""
        self.on_done_changed(self.goal, bool(self.checkbox.value))

    def show_state(self, progress: float, blockers: list[Goal]) -> None:
        """Display the state of the goal. The caller updates the page."""
        is_done = self.goal.is_done
        self.checkbox.value = is_done
        self.checkbox.disabled = bool(blockers) and not is_done
        self.main_container.opacity = 0.5 if is_done else 1.0
        self.inline_label.set_strikethrough(is_done)

        self.progress_text.visible = bool(self.goal.child_goals)
        # Rounded down: 100 % only when everything is achieved
        self.progress_text.value = f"{int(progress * 100)} %"

        if blockers and not is_done:
            self.edit_button.icon = ft.Icons.LOCK
            self.edit_button.tooltip = "Bloqué par : " + ", ".join(
                b.name for b in blockers
            )
        else:
            self.edit_button.icon = ft.Icons.TUNE
            self.edit_button.tooltip = "Priorité et dépendances"


class Connection(cv.Canvas):
    """Connection is the view for the connection between two goals."""

    def __init__(
        self,
        start_view: GoalView,
        end_view: GoalView,
        color: str = ft.Colors.GREY_400,
    ) -> None:
        super().__init__(expand=True)
        self.start_view = start_view
        self.end_view = end_view
        self.path = cv.Path(
            [cv.Path.MoveTo(0, 0)],
            paint=ft.Paint(stroke_width=4, color=color, style=ft.PaintingStyle.STROKE),
        )
        self.shapes = [self.path]

    def update_path(self) -> None:
        """Update the path for a horizontal (Left-to-Right) connection."""
        # Start point: Middle-Right of the parent node
        # Note: adding an offset for the 'Add' button if necessary
        x1 = (
            self.start_view.left + GOAL_NODE_WIDTH + 40
        )  # +40 to account for the Add button
        y1 = self.start_view.top + (GOAL_NODE_HEIGHT / 2)

        # End point: Middle-Left of the child node
        x2 = self.end_view.left
        y2 = self.end_view.top + (GOAL_NODE_HEIGHT / 2)

        # Horizontal offset for the Bezier curve
        h_offset = abs(x2 - x1) / 2

        self.path.elements = [
            cv.Path.MoveTo(x1, y1),
            cv.Path.CubicTo(
                x1 + h_offset,  # Control point 1 (pulls right)
                y1,
                x2 - h_offset,  # Control point 2 (pulls left)
                y2,
                x2,
                y2,
            ),
        ]
        try:
            if self.page is not None:
                self.update()
        except RuntimeError:
            pass

    def did_mount(self) -> None:
        """Did mount the connection."""
        self.update_path()


class DependencyLink(Connection):
    """Dashed arrow from a goal to a goal it blocks."""

    ARROW_SIZE = 8

    def __init__(self, start_view: GoalView, end_view: GoalView) -> None:
        super().__init__(start_view, end_view)
        self.path.paint = ft.Paint(
            stroke_width=2,
            color=ft.Colors.RED_400,
            style=ft.PaintingStyle.STROKE,
            stroke_dash_pattern=[6, 5],
        )
        self.arrow = cv.Path(
            [cv.Path.MoveTo(0, 0)], paint=ft.Paint(color=ft.Colors.RED_400)
        )
        self.shapes = [self.path, self.arrow]

    def update_path(self) -> None:
        """Leave and enter by the top or bottom edges, unlike subgoal links."""
        x1 = (self.start_view.left or 0) + GOAL_NODE_WIDTH / 2
        x2 = (self.end_view.left or 0) + GOAL_NODE_WIDTH / 2
        top1 = self.start_view.top or 0
        top2 = self.end_view.top or 0
        # 1 when the arrow points down to the blocked goal, -1 when it points up
        direction = 1 if top2 > top1 else -1
        y1 = top1 + (GOAL_NODE_HEIGHT if direction == 1 else 0)
        if top1 == top2:  # Same row: go over the nodes
            y2, direction = top2, 1
            control1, control2 = y1 - 35, y2 - 35
        else:
            y2 = top2 + (0 if direction == 1 else GOAL_NODE_HEIGHT)
            bend = max(abs(y2 - y1) / 2, 20) * direction
            control1, control2 = y1 + bend, y2 - bend

        base = y2 - self.ARROW_SIZE * direction
        self.path.elements = [
            cv.Path.MoveTo(x1, y1),
            cv.Path.CubicTo(x1, control1, x2, control2, x2, base),
        ]
        self.arrow.elements = [
            cv.Path.MoveTo(x2, y2),
            cv.Path.LineTo(x2 - self.ARROW_SIZE * 0.7, base),
            cv.Path.LineTo(x2 + self.ARROW_SIZE * 0.7, base),
            cv.Path.Close(),
        ]
        try:
            self.update()
        except RuntimeError:
            pass  # Not on the page yet: did_mount draws it
