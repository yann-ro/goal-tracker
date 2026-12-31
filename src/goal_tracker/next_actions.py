"""Side panel listing the goals that can be worked on now."""

from __future__ import annotations

import flet as ft

from .constants import NEXT_ACTIONS_WIDTH
from .goal import Goal
from .graph import goal_path, next_actions
from .project import ProjectView
from .theme import DEPENDENCY_COLOR


class NextActionsPanel(ft.Container):
    """Goals that nothing blocks, most useful first. Ticking one completes it."""

    def __init__(self) -> None:
        super().__init__(
            width=NEXT_ACTIONS_WIDTH,
            visible=False,
            padding=ft.Padding.only(left=16, right=16, top=16),
            border=ft.Border.only(left=ft.BorderSide(1, ft.Colors.OUTLINE_VARIANT)),
            bgcolor=ft.Colors.SURFACE_CONTAINER_LOWEST,
        )

    def show_project(self, view: ProjectView) -> None:
        """Rebuild the list for a project. The caller updates the page."""
        goals = next_actions(view.project.main_goal)
        self.content = ft.Column(
            [
                ft.Text("Que faire maintenant ?", size=16, weight=ft.FontWeight.W_600),
                ft.Text(
                    "Rien ne bloque ces objectifs. Les plus utiles sont en premier."
                    if goals
                    else "Tout est terminé.",
                    size=12,
                    color=ft.Colors.ON_SURFACE_VARIANT,
                ),
                ft.Column(
                    [self._build_row(view, goal) for goal in goals],
                    scroll=ft.ScrollMode.AUTO,
                    spacing=0,
                    expand=True,
                ),
            ],
            spacing=4,
        )

    def _build_row(self, view: ProjectView, goal: Goal) -> ft.Control:
        color = goal.view.color if goal.view else ft.Colors.PRIMARY
        details = []
        parent = goal.parent_goals
        if parent is not None and parent.parent_goals is not None:
            details.append(goal_path(parent))
        if goal.child_goals:
            details.append("Sous-objectifs terminés, à valider")
        if goal.priority < 0:
            details.append("Priorité basse")
        return ft.Container(
            ft.Row(
                [
                    ft.Checkbox(
                        value=False,
                        shape=ft.CircleBorder(),
                        active_color=color,
                        border_side=ft.BorderSide(2, color),
                        on_change=lambda _: view.set_goal_done(goal, True),
                    ),
                    ft.Column(
                        [
                            ft.Text(
                                goal.name,
                                max_lines=2,
                                overflow=ft.TextOverflow.ELLIPSIS,
                            ),
                            *[
                                ft.Text(
                                    detail,
                                    size=12,
                                    max_lines=1,
                                    overflow=ft.TextOverflow.ELLIPSIS,
                                    color=ft.Colors.ON_SURFACE_VARIANT,
                                )
                                for detail in details
                            ],
                        ],
                        spacing=0,
                        expand=True,
                    ),
                    ft.Icon(
                        ft.Icons.FLAG,
                        size=16,
                        color=DEPENDENCY_COLOR,
                        tooltip="Priorité haute",
                        visible=goal.priority > 0,
                    ),
                ],
                spacing=4,
            ),
            padding=ft.Padding.symmetric(vertical=8),
            border=ft.Border.only(bottom=ft.BorderSide(1, ft.Colors.OUTLINE_VARIANT)),
        )
