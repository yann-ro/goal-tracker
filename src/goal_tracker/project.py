from __future__ import annotations
from dataclasses import dataclass, field
from typing import Callable
import flet as ft

from .constants import (
    LAYOUT_STEP_X,
    LAYOUT_STEP_Y,
    LAYOUT_X_0,
    LAYOUT_Y_0,
)
from .goal import Goal, GoalView, Connection


@dataclass
class Project:
    """Single source of truth for project data (name, goals)."""

    name: str = ""
    description: str = ""
    main_goal: Goal = field(default_factory=lambda: Goal(name="main_goal"))


class ProjectView:
    """ProjectView with screen-aware dynamic sizing and 2D scrolling."""

    BRANCH_COLORS = (
        ft.Colors.BLUE_400,
        ft.Colors.GREEN_400,
        ft.Colors.PURPLE_400,
        ft.Colors.ORANGE_400,
        ft.Colors.PINK_400,
        ft.Colors.CYAN_400,
    )

    def __init__(
        self,
        project: Project,
        page: ft.Page,
        on_project_changed: Callable[[], None] | None = None,
    ):
        self.page = page
        self.project = project
        self.on_project_changed = on_project_changed

        # Initialize canvas using the current window size as the base floor
        self.canvas = ft.Stack(width=self.page.width, height=self.page.height)
        self.connections: list[Connection] = []

        self.max_reach_x = 0
        self.max_reach_y = 0

        # Register a resize listener so the canvas grows if the window grows
        self.page.on_resized = self.handle_window_resize

        self.init_page()

    @property
    def name(self) -> str:
        return self.project.name

    def handle_window_resize(self, e):
        """Callback for window resize events."""
        self.update_canvas_size()

    def update_canvas_size(self):
        """Logic to ensure canvas is the larger of (Tree Size) or (Window Size)."""
        new_width = max(self.max_reach_x, self.page.width)
        new_height = max(self.max_reach_y, self.page.height)

        if self.canvas.width != new_width or self.canvas.height != new_height:
            self.canvas.width = new_width
            self.canvas.height = new_height
            try:
                # Only update if the canvas is already attached to the page
                self.canvas.update()
            except Exception:
                pass

    def init_page(self) -> None:
        """Initialize the layout structure with 2D scrolling."""
        # Row (Horizontal) inside Column (Vertical) handles 2D scrolling
        self.content = ft.Column(
            [
                ft.Row(
                    [self.canvas],
                    scroll=ft.ScrollMode.ALWAYS,
                    expand=True,
                ),
            ],
            scroll=ft.ScrollMode.ALWAYS,
            expand=True,
        )

        # 1. Build tree structure (adds GoalViews to canvas.controls)
        self._build_canvas_from_goal_tree(
            self.project.main_goal, LAYOUT_X_0, LAYOUT_Y_0, parent_color=None
        )

        # 2. Position nodes. silent=True prevents crashing during initialization
        self.auto_layout(self.project.main_goal, LAYOUT_X_0, LAYOUT_Y_0, silent=True)

        # 3. Draw connection lines
        self.refresh_links()

    def _build_canvas_from_goal_tree(
        self, goal: Goal, x: int, y: int, parent_color: str | None = None
    ) -> None:
        if goal.view is not None:
            return

        node_color = (
            ft.Colors.AMBER
            if goal == self.project.main_goal
            else (parent_color or ft.Colors.AMBER)
        )
        self.add_goal(goal, x, y, color=node_color)

        for i, child in enumerate(goal.child_goals):
            child_color = (
                self.BRANCH_COLORS[i % len(self.BRANCH_COLORS)]
                if goal == self.project.main_goal
                else node_color
            )
            self._build_canvas_from_goal_tree(child, 0, 0, parent_color=child_color)

    def add_goal(
        self, goal: Goal, x: int, y: int, color: str = ft.Colors.AMBER
    ) -> None:
        _view = GoalView(
            goal=goal,
            x=x,
            y=y,
            on_delete=self.delete_goal,
            on_add_subgoal=self.add_subgoal,
            on_move=self.refresh_links,
            on_goal_changed=self.on_project_changed,
            color=color,
        )
        goal.view = _view

        if goal.parent_goals and goal.parent_goals.view:
            conn = Connection(goal.parent_goals.view, _view, color=color)
            self.connections.append(conn)
            self.canvas.controls.insert(0, conn)

        self.canvas.controls.append(_view)

    def auto_layout(self, goal, start_x, start_y, silent: bool = False):
        """Recursively positions nodes horizontally (Left-to-Right)."""
        if goal == self.project.main_goal:
            self.max_reach_x = 0
            self.max_reach_y = 0

        if goal.view:
            goal.view.left = start_x
            goal.view.top = start_y

            # Track furthest points (X is now depth, Y is now width)
            self.max_reach_x = max(self.max_reach_x, start_x + (LAYOUT_STEP_X * 2))
            self.max_reach_y = max(self.max_reach_y, start_y + (LAYOUT_STEP_Y * 2))

        if not goal.child_goals:
            return LAYOUT_STEP_Y  # Return height occupied

        total_subtree_height = 0
        current_y = start_y

        for child in goal.child_goals:
            # Pass start_x + LAYOUT_STEP_X to move the child to the RIGHT
            child_height = self.auto_layout(
                child, start_x + LAYOUT_STEP_X, current_y, silent=silent
            )
            total_subtree_height += child_height
            current_y += child_height

        # Center the parent vertically relative to its children
        if len(goal.child_goals) > 0:
            center_offset = (total_subtree_height - LAYOUT_STEP_Y) / 2
            goal.view.top = start_y + center_offset

        if goal == self.project.main_goal:
            if not silent:
                self.update_canvas_size()
            else:
                page_w = self.page.width if self.page.width else 1000
                page_h = self.page.height if self.page.height else 1000
                self.canvas.width = max(self.max_reach_x, page_w)
                self.canvas.height = max(self.max_reach_y, page_h)

        return max(total_subtree_height, LAYOUT_STEP_Y)

    def add_subgoal(self, goal):
        n_child_goals = len(goal.child_goals)
        _goal = Goal(name=f"{goal.name}.{n_child_goals}", parent_goals=goal)
        goal.child_goals.append(_goal)

        branch_color = (
            self.BRANCH_COLORS[n_child_goals % len(self.BRANCH_COLORS)]
            if goal == self.project.main_goal
            else goal.view.main_container.bgcolor
        )

        self.add_goal(_goal, 0, 0, color=branch_color)
        self.auto_layout(self.project.main_goal, LAYOUT_X_0, LAYOUT_Y_0, silent=False)
        self.refresh_links()

        if self.on_project_changed:
            self.on_project_changed()

    def delete_goal(self, goal_view: GoalView) -> None:
        if goal_view in self.canvas.controls:
            self.canvas.controls.remove(goal_view)

        self._recursive_delete(goal_view.goal)

        if goal_view.goal.parent_goals:
            goal_view.goal.parent_goals.child_goals.remove(goal_view.goal)

        self.auto_layout(self.project.main_goal, LAYOUT_X_0, LAYOUT_Y_0, silent=False)
        self.refresh_links()

        if self.on_project_changed:
            self.on_project_changed()

    def refresh_links(self) -> None:
        for conn in self.connections:
            conn.update_path()

    def _recursive_delete(self, goal_to_remove):
        for child in list(goal_to_remove.child_goals):
            self._recursive_delete(child)

        if goal_to_remove.view and goal_to_remove.view in self.canvas.controls:
            self.canvas.controls.remove(goal_to_remove.view)

        self.connections = [
            c
            for c in self.connections
            if c.start_view != goal_to_remove.view and c.end_view != goal_to_remove.view
        ]

        for ctrl in list(self.canvas.controls):
            if isinstance(ctrl, Connection):
                if (
                    ctrl.start_view == goal_to_remove.view
                    or ctrl.end_view == goal_to_remove.view
                ):
                    self.canvas.controls.remove(ctrl)
