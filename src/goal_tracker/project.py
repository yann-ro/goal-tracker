"""ProjectView is the view for the project."""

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
    """ProjectView is the view for the project."""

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
        self.canvas = ft.Stack(expand=True)
        self.connections: list[Connection] = []
        self.init_page()

    @property
    def name(self) -> str:
        """Single source of truth: project name from model."""
        return self.project.name

    def init_page(self) -> None:
        """Initialize the page. Builds content (no title); caller adds it to the layout."""
        self.canvas.width = 5000
        self.canvas.height = 5000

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
        # Build canvas from existing tree (e.g. after load) or just the root
        self._build_canvas_from_goal_tree(
            self.project.main_goal, LAYOUT_X_0, LAYOUT_Y_0, parent_color=None
        )
        self.auto_layout(self.project.main_goal, LAYOUT_X_0, LAYOUT_Y_0)
        self.refresh_links()

    def _build_canvas_from_goal_tree(
        self, goal: Goal, x: int, y: int, parent_color: str | None = None
    ) -> None:
        """Add goal and all its descendants to the canvas (for loaded projects)."""
        if goal.view is not None:
            return
        # Determine color: main goal is AMBER, others inherit from parent_color
        if goal == self.project.main_goal:
            node_color = ft.Colors.AMBER
        elif parent_color is not None:
            node_color = parent_color
        else:
            node_color = ft.Colors.AMBER  # Fallback
        self.add_goal(goal, x, y, color=node_color)
        # Recursively add children with correct colors
        for i, child in enumerate(goal.child_goals):
            if goal == self.project.main_goal:
                # Level 1 subgoals: use BRANCH_COLORS
                child_color = self.BRANCH_COLORS[i % len(self.BRANCH_COLORS)]
            else:
                # Level 2+: inherit parent's color
                child_color = node_color
            self._build_canvas_from_goal_tree(child, 0, 0, parent_color=child_color)

    def delete_goal(self, goal_view: GoalView) -> None:
        """Delete a goal from the project."""
        self.canvas.controls.remove(goal_view)
        self._recursive_delete(goal_view.goal)

        if goal_view.goal.parent_goals:
            goal_view.goal.parent_goals.child_goals.remove(goal_view.goal)

        self.auto_layout(self.project.main_goal, LAYOUT_X_0, LAYOUT_Y_0)
        self.refresh_links()
        self.canvas.update()
        if self.on_project_changed:
            self.on_project_changed()

    def add_goal(
        self, goal: Goal, x: int, y: int, color: str = ft.Colors.AMBER
    ) -> None:
        """Add a goal to the project."""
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

        # Only update if canvas is already on the page
        try:
            if self.canvas.page is not None:
                self.canvas.update()
        except RuntimeError:
            # Canvas not yet on page, will update when added
            pass

        # Refresh links (works even if not on page yet)
        self.refresh_links()
        if self.on_project_changed:
            self.on_project_changed()

    def add_subgoal(self, goal):
        """Add a subgoal to a goal."""
        n_child_goals = len(goal.child_goals)
        _goal = Goal(name=f"{goal.name}.{n_child_goals}", parent_goals=goal)
        goal.child_goals.append(_goal)

        if goal == self.project.main_goal:
            # This is a Level 1 subgoal, pick a new color from the list
            branch_color = self.BRANCH_COLORS[n_child_goals % len(self.BRANCH_COLORS)]
        else:
            # This is Level 2+, inherit color from the parent's view
            branch_color = goal.view.main_container.bgcolor

        # Add it to the canvas first so it has a view
        self.add_goal(_goal, 0, 0, color=branch_color)

        # Recalculate everything starting from the root
        self.auto_layout(self.project.main_goal, LAYOUT_X_0, LAYOUT_Y_0)

        self.refresh_links()
        # Only update if canvas is already on the page
        try:
            if self.canvas.page is not None:
                self.canvas.update()
        except RuntimeError:
            # Canvas not yet on page, will update when added
            pass
        if self.on_project_changed:
            self.on_project_changed()

    def refresh_links(self) -> None:
        """Refresh the links between the goals."""
        for conn in self.connections:
            conn.update_path()

    def auto_layout(self, goal, start_x, start_y):
        """Auto layout the goals in the project."""
        # 1. Update this goal's view position
        if goal.view:
            goal.view.left = start_x
            goal.view.top = start_y

        if not goal.child_goals:
            return LAYOUT_STEP_X  # Return the width this single node occupies

        total_subtree_width = 0
        current_x = start_x

        # 2. Recursively position children
        for child in goal.child_goals:
            child_width = self.auto_layout(child, current_x, start_y + LAYOUT_STEP_Y)
            total_subtree_width += child_width
            current_x += child_width

        # 3. Center the parent above its children
        if len(goal.child_goals) > 0:
            center_offset = (total_subtree_width - LAYOUT_STEP_X) / 2
            # If you want the parent to stay centered, uncomment below:
            goal.view.left = start_x + center_offset

        return max(total_subtree_width, LAYOUT_STEP_X)

    def _recursive_delete(self, goal_to_remove):
        # Delete all sub-children first
        for child in list(goal_to_remove.child_goals):
            self._recursive_delete(child)

        # Remove the GoalView from the canvas
        if goal_to_remove.view in self.canvas.controls:
            self.canvas.controls.remove(goal_to_remove.view)

        # Remove all connections associated with this goal
        self.connections = [
            c
            for c in self.connections
            if c.start_view != goal_to_remove.view and c.end_view != goal_to_remove.view
        ]

        # Remove the connection lines from the canvas controls
        for conn in list(self.canvas.controls):
            if isinstance(conn, Connection):
                if (
                    conn.start_view == goal_to_remove.view
                    or conn.end_view == goal_to_remove.view
                ):
                    self.canvas.controls.remove(conn)
