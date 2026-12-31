"""Goal model and GoalView / Connection UI."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from uuid import uuid4

import flet as ft
import flet.canvas as cv

from .components import InlineEditText
from .constants import ADD_BUTTON_SIZE, GOAL_NODE_HEIGHT, GOAL_NODE_WIDTH
from .theme import CARD_RADIUS, DEPENDENCY_COLOR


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
        name, n = "Nouvel objectif", 2
        while name in used:
            name = f"Nouvel objectif {n}"
            n += 1
        return name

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
    """Card of a goal: its state, its name, its progress and its actions."""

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
        color: str = ft.Colors.PRIMARY,
    ):
        super().__init__()
        self.goal = goal
        self.color = color
        self.on_delete = on_delete
        self.on_add_subgoal = on_add_subgoal
        self.on_done_changed = on_done_changed
        self.on_goal_changed = on_goal_changed

        self.left = x
        self.top = y
        self.on_tap = lambda _: None

        # The main goal is the root of the graph: it stands out, cannot be
        # deleted, and cannot be blocked since it already waits for all the others
        self.is_root = goal.parent_goals is None
        self.text_color = ft.Colors.ON_PRIMARY if self.is_root else ft.Colors.ON_SURFACE
        muted_color = (
            ft.Colors.ON_PRIMARY if self.is_root else ft.Colors.ON_SURFACE_VARIANT
        )

        self.checkbox = ft.Checkbox(
            shape=ft.CircleBorder(),
            active_color=ft.Colors.ON_PRIMARY if self.is_root else color,
            check_color=ft.Colors.PRIMARY if self.is_root else "#FFFFFF",
            border_side=ft.BorderSide(2, muted_color if self.is_root else color),
            on_change=self.handle_check,
        )

        def _on_name_save(new_name: str) -> None:
            goal.name = new_name
            self.on_goal_changed()

        self.inline_label = InlineEditText(
            value=goal.name, on_save=_on_name_save, color=self.text_color
        )
        self.blocked_text = ft.Text(
            size=12,
            color=DEPENDENCY_COLOR,
            max_lines=1,
            overflow=ft.TextOverflow.ELLIPSIS,
        )
        self.priority_icon = ft.Icon(ft.Icons.FLAG, size=16)
        self.progress_text = ft.Text(
            size=12, weight=ft.FontWeight.W_600, color=muted_color
        )
        self.progress_bar = ft.ProgressBar(
            bar_height=4,
            color=ft.Colors.ON_PRIMARY if self.is_root else color,
            bgcolor=ft.Colors.with_opacity(0.25, muted_color),
        )

        self.main_container = ft.Container(
            content=ft.Column(
                [
                    ft.Row(
                        [
                            ft.Container(
                                width=4,
                                height=GOAL_NODE_HEIGHT,
                                bgcolor=color,
                            ),
                            self.checkbox,
                            ft.Column(
                                [self.inline_label, self.blocked_text],
                                spacing=0,
                                alignment=ft.MainAxisAlignment.CENTER,
                                expand=True,
                            ),
                            self.priority_icon,
                            self.progress_text,
                            self._build_menu(on_edit, muted_color),
                        ],
                        spacing=2,
                        expand=True,
                    ),
                    self.progress_bar,
                ],
                spacing=0,
            ),
            width=GOAL_NODE_WIDTH,
            height=GOAL_NODE_HEIGHT,
            bgcolor=(
                ft.Colors.PRIMARY
                if self.is_root
                else ft.Colors.SURFACE_CONTAINER_LOWEST
            ),
            border=ft.Border.all(
                1, ft.Colors.PRIMARY if self.is_root else ft.Colors.OUTLINE_VARIANT
            ),
            border_radius=CARD_RADIUS,
            clip_behavior=ft.ClipBehavior.ANTI_ALIAS,
            shadow=ft.BoxShadow(
                blur_radius=10,
                offset=ft.Offset(0, 2),
                color=ft.Colors.with_opacity(0.08, "#000000"),
            ),
        )

        self.content = ft.Row(
            controls=[
                self.main_container,
                ft.IconButton(
                    icon=ft.Icons.ADD,
                    icon_size=16,
                    icon_color=color,
                    bgcolor=ft.Colors.SURFACE_CONTAINER_LOWEST,
                    width=ADD_BUTTON_SIZE,
                    height=ADD_BUTTON_SIZE,
                    padding=0,
                    style=ft.ButtonStyle(
                        shape=ft.CircleBorder(), side=ft.BorderSide(1.5, color)
                    ),
                    tooltip="Ajouter un sous-objectif",
                    on_click=lambda _: self.on_add_subgoal(self.goal),
                ),
            ],
            spacing=8,
            tight=True,
        )

    def _build_menu(
        self, on_edit: Callable[[Goal], None], icon_color: str
    ) -> ft.PopupMenuButton:
        items = [
            ft.PopupMenuItem(
                content="Renommer",
                icon=ft.Icons.EDIT_OUTLINED,
                on_click=self.inline_label.start_edit,
            )
        ]
        if not self.is_root:
            items += [
                ft.PopupMenuItem(
                    content="Priorité et dépendances",
                    icon=ft.Icons.TUNE,
                    on_click=lambda _: on_edit(self.goal),
                ),
                ft.PopupMenuItem(
                    content="Supprimer",
                    icon=ft.Icons.DELETE_OUTLINE,
                    on_click=lambda _: self.on_delete(self),
                ),
            ]
        return ft.PopupMenuButton(
            items=items,
            icon=ft.Icons.MORE_VERT,
            icon_color=icon_color,
            icon_size=18,
            padding=4,
            bgcolor=ft.Colors.SURFACE_CONTAINER_LOWEST,
            shape=ft.RoundedRectangleBorder(radius=10),
            tooltip="Actions",
        )

    def handle_check(self, e: ft.ControlEvent) -> None:
        """Handle the check event."""
        self.on_done_changed(self.goal, bool(self.checkbox.value))

    def show_state(self, progress: float, blockers: list[Goal]) -> None:
        """Display the state of the goal. The caller updates the page."""
        is_done = self.goal.is_done
        is_blocked = bool(blockers) and not is_done
        is_muted = (is_done or is_blocked) and not self.is_root

        self.checkbox.value = is_done
        self.checkbox.disabled = is_blocked
        self.inline_label.show_done(
            is_done, ft.Colors.ON_SURFACE_VARIANT if is_muted else self.text_color
        )
        if not self.is_root:
            self.main_container.bgcolor = (
                ft.Colors.SURFACE_CONTAINER
                if is_muted
                else ft.Colors.SURFACE_CONTAINER_LOWEST
            )

        names = ", ".join(b.name for b in blockers)
        self.blocked_text.visible = is_blocked
        self.blocked_text.value = f"Bloqué par {names}"
        self.blocked_text.tooltip = self.blocked_text.value
        # Leave room for the line below the name
        self.inline_label.text_control.max_lines = 1 if is_blocked else 2

        priority = self.goal.priority
        self.priority_icon.visible = priority != 0 and not is_done
        self.priority_icon.icon = ft.Icons.FLAG if priority > 0 else ft.Icons.SOUTH
        self.priority_icon.color = (
            DEPENDENCY_COLOR if priority > 0 else ft.Colors.ON_SURFACE_VARIANT
        )
        self.priority_icon.tooltip = (
            "Priorité haute" if priority > 0 else "Priorité basse"
        )

        has_children = bool(self.goal.child_goals)
        self.progress_text.visible = has_children
        self.progress_bar.visible = has_children
        # Rounded down: 100 % only when everything is achieved
        self.progress_text.value = f"{int(progress * 100)} %"
        self.progress_bar.value = progress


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
            paint=ft.Paint(stroke_width=2, color=color, style=ft.PaintingStyle.STROKE),
        )
        self.shapes = [self.path]

    def update_path(self) -> None:
        """Update the path for a horizontal (Left-to-Right) connection."""
        # From the add button of the parent to the left edge of the child
        x1 = (self.start_view.left or 0) + GOAL_NODE_WIDTH + 8 + ADD_BUTTON_SIZE
        y1 = (self.start_view.top or 0) + GOAL_NODE_HEIGHT / 2
        x2 = self.end_view.left or 0
        y2 = (self.end_view.top or 0) + GOAL_NODE_HEIGHT / 2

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
            color=DEPENDENCY_COLOR,
            style=ft.PaintingStyle.STROKE,
            stroke_dash_pattern=[6, 5],
        )
        self.arrow = cv.Path(
            [cv.Path.MoveTo(0, 0)], paint=ft.Paint(color=DEPENDENCY_COLOR)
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
