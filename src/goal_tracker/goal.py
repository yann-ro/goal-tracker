""""""

from __future__ import annotations
from dataclasses import dataclass, field
import flet as ft
import flet.canvas as cv


@dataclass
class Goal:
    """Goal is the model for the goal."""

    name: str = ""
    description: str = ""
    is_done: bool = False
    priority: float = 0
    parent_goals: Goal | None = None
    child_goals: list[Goal] = field(default_factory=list)
    view = None
    collapsed: bool = False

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
        on_delete,
        on_add_subgoal,
        on_move,
        color=ft.Colors.AMBER,
    ):
        super().__init__()
        self.goal = goal
        self.on_delete = on_delete
        self.on_add_subgoal = on_add_subgoal
        self.on_move = on_move
        self.on_double_tap = self.enable_edit_mode

        self.left = x
        self.top = y

        self.on_pan_update = self.handle_pan_update

        self.checkbox = ft.Checkbox(
            fill_color=ft.Colors.GREEN,
            shape=ft.CircleBorder(),
            on_change=self.handle_check,
        )

        # 1. Update the Text control
        self.text_control = ft.Text(
            value=goal.name,
            weight="bold",
            text_align=ft.TextAlign.CENTER,  # Horizontal center of text
        )

        # 2. Update the TextField control
        self.edit_control = ft.TextField(
            value=goal.name,
            visible=False,
            text_size=14,
            text_align=ft.TextAlign.CENTER,  # Horizontal center of input
            border=ft.InputBorder.NONE,  # Removes the border that shifts the text
            cursor_color=ft.Colors.BLACK,
            on_submit=self.save_text,
            on_blur=self.save_text,
        )

        # 3. Update the Text Container
        self.text_container = ft.Container(
            content=ft.Column(
                [self.text_control, self.edit_control],
                alignment=ft.MainAxisAlignment.CENTER,  # Vertical center
                horizontal_alignment=ft.CrossAxisAlignment.CENTER,  # Horizontal center
            ),
            alignment=ft.Alignment.CENTER,  # Forces the container itself to center content
            expand=True,
        )

        self.main_container = ft.Container(
            content=ft.Row(
                controls=[
                    self.checkbox,
                    self.text_container,
                    ft.IconButton(
                        icon=ft.Icons.DELETE_OUTLINE,
                        icon_size=18,
                        on_click=lambda _: self.on_delete(self),
                    ),
                ],
            ),
            width=220,
            height=60,
            bgcolor=color,
            padding=ft.Padding.only(left=5, right=10),
            border=ft.Border.all(2, ft.Colors.BLACK38),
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

    def handle_pan_update(self, e: ft.DragUpdateEvent):
        """Handle the pan update event."""
        self.top += e.delta_y
        self.left += e.delta_x
        self.update()
        if self.on_move:
            self.on_move()

    def handle_check(self, e):
        """Handle the check event."""
        is_done = self.checkbox.value
        self.main_container.opacity = 0.5 if is_done else 1.0
        self.text_container.style = ft.TextStyle(
            decoration=ft.TextDecoration.LINE_THROUGH
            if is_done
            else ft.TextDecoration.NONE
        )
        self.update()

    def enable_edit_mode(self, e):
        """Switch from Text to TextField on double click."""
        self.text_control.visible = False
        self.edit_control.visible = True
        self.edit_control.focus()
        self.update()

    def save_text(self, e):
        """Save text and switch back to display mode."""
        if self.edit_control.visible:
            new_value = self.edit_control.value
            self.goal.name = new_value
            self.text_control.value = new_value

            self.text_control.visible = True
            self.edit_control.visible = False
            self.update()


class Connection(cv.Canvas):
    """Connection is the view for the connection between two goals."""

    def __init__(self, start_view, end_view, color=ft.Colors.GREY_400):
        """Initialize the connection."""
        super().__init__(expand=True)
        self.start_view = start_view
        self.end_view = end_view
        self.path = cv.Path(
            [cv.Path.MoveTo(0, 0)],
            paint=ft.Paint(stroke_width=4, color=color, style=ft.PaintingStyle.STROKE),
        )
        self.shapes = [self.path]

    def update_path(self):
        """Update the path of the connection."""
        # ANCHORS: Center-Bottom of Parent -> Center-Top of Child
        x1 = self.start_view.left + (220 / 2)  # Center of the amber box
        y1 = self.start_view.top + 60  # Bottom of the box

        x2 = self.end_view.left + (220 / 2)  # Center of the box
        y2 = self.end_view.top  # Top of the box
        v_offset = abs(y2 - y1) / 2

        self.path.elements = [
            cv.Path.MoveTo(x1, y1),
            cv.Path.CubicTo(
                x1,
                y1 + v_offset,  # Control point 1: Pulls DOWN from start
                x2,
                y2 - v_offset,
                x2,
                y2,  # End point
            ),
        ]
        if self.page:
            self.update()

    def did_mount(self):
        """Did mount the connection."""
        self.update_path()
