from __future__ import annotations
from dataclasses import dataclass, field
import flet as ft


@dataclass
class Goal:
    name: str = ""
    description: str = ""
    is_done: bool = False
    priority: float = 0
    parent_goals: Goal | None = None
    child_goals: list[Goal] = field(default_factory=list)
    view = None

    def update_priority(self, new_priority: float) -> None:
        self.priority = new_priority

    def mark_as_done(self) -> None:
        self.is_done = True

    def update_description(self, new_description: str) -> None:
        self.description = new_description


class GoalView(ft.GestureDetector):
    def __init__(self, goal, x, y, on_delete, on_add_subgoal):
        super().__init__()
        self.goal = goal
        self.on_delete = on_delete
        self.on_add_subgoal = on_add_subgoal

        self.left = x
        self.top = y

        self.on_pan_update = self.handle_pan_update

        self.checkbox = ft.Checkbox(
            fill_color=ft.Colors.GREEN,
            shape=ft.CircleBorder(),
            on_change=self.handle_check,
        )

        self.text_display = ft.Text(
            value=goal.name, weight="bold", expand=True, text_align="center"
        )

        self.main_container = ft.Container(
            content=ft.Row(
                controls=[
                    self.checkbox,
                    self.text_display,
                    ft.IconButton(
                        icon=ft.Icons.DELETE_OUTLINE,
                        icon_size=18,
                        on_click=lambda _: self.on_delete(self),
                    ),
                ],
            ),
            width=220,
            height=60,
            bgcolor=ft.Colors.AMBER,
            padding=ft.Padding.only(left=5, right=10),
            border=ft.Border.all(2, ft.Colors.OUTLINE),
            border_radius=30,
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
        self.top += e.delta_y
        self.left += e.delta_x
        self.update()

    def handle_check(self, e):
        is_done = self.checkbox.value
        self.main_container.opacity = 0.5 if is_done else 1.0
        self.text_display.style = ft.TextStyle(
            decoration=ft.TextDecoration.LINE_THROUGH
            if is_done
            else ft.TextDecoration.NONE
        )
        self.update()
