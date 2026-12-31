"""Side panel listing the goals that can be worked on now."""

from __future__ import annotations

import flet as ft

from .constants import NEXT_ACTIONS_WIDTH
from .goal import Goal
from .graph import goal_path, next_actions
from .project import ProjectView


class NextActionsPanel(ft.Container):
    """Goals that nothing blocks, most useful first. Ticking one completes it."""

    def __init__(self) -> None:
        super().__init__(
            width=NEXT_ACTIONS_WIDTH,
            visible=False,
            padding=10,
            border_radius=8,
            bgcolor=ft.Colors.SURFACE_CONTAINER,
        )

    def show_project(self, view: ProjectView) -> None:
        """Rebuild the list for a project. The caller updates the page."""
        goals = next_actions(view.project.main_goal)
        self.content = ft.Column(
            [
                ft.Text("Que faire maintenant ?", size=16, weight=ft.FontWeight.BOLD),
                *[self._build_row(view, goal) for goal in goals],
                *([] if goals else [ft.Text("Tout est terminé.")]),
            ],
            scroll=ft.ScrollMode.AUTO,
            expand=True,
        )

    def _build_row(self, view: ProjectView, goal: Goal) -> ft.Control:
        details = []
        if goal.priority > 0:
            details.append("Priorité haute")
        elif goal.priority < 0:
            details.append("Priorité basse")
        if goal.child_goals:
            details.append("Sous-objectifs terminés, à valider")
        parent = goal.parent_goals
        if parent is not None and parent.parent_goals is not None:
            details.append(goal_path(parent))
        return ft.Row(
            [
                ft.Checkbox(
                    value=False, on_change=lambda _: view.set_goal_done(goal, True)
                ),
                ft.Column(
                    [
                        ft.Text(
                            goal.name, max_lines=2, overflow=ft.TextOverflow.ELLIPSIS
                        ),
                        *[
                            ft.Text(
                                d,
                                size=12,
                                max_lines=1,
                                color=ft.Colors.ON_SURFACE_VARIANT,
                            )
                            for d in details
                        ],
                    ],
                    spacing=0,
                    expand=True,
                ),
            ]
        )
