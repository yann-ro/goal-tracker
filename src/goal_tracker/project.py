from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field

import flet as ft

from .components import confirm_deletion
from .constants import (
    CANVAS_MARGIN_X,
    CANVAS_MARGIN_Y,
    LAYOUT_STEP_X,
    LAYOUT_STEP_Y,
    LAYOUT_X_0,
    LAYOUT_Y_0,
)
from .goal import Connection, DependencyLink, Goal, GoalView
from .goal_dialog import show_goal_dialog
from .graph import (
    iter_goals,
    open_blockers,
    progress,
    remove_from_dependencies,
    would_create_cycle,
)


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

        self.canvas = ft.Stack()
        self.connections: list[Connection] = []

        self.max_reach_x = 0
        self.max_reach_y = 0
        # Width used next to the canvas by the side panel, when it is open
        self.side_panel_width = 0

        self.init_page()

    @property
    def name(self) -> str:
        return self.project.name

    def update_canvas_size(self) -> None:
        """Make the canvas fit the tree, and at least fill the visible area."""
        self.canvas.width = max(
            self.max_reach_x,
            (self.page.width or 1000) - CANVAS_MARGIN_X - self.side_panel_width,
        )
        self.canvas.height = max(
            self.max_reach_y, (self.page.height or 1000) - CANVAS_MARGIN_Y
        )
        self._update_canvas()

    def _update_canvas(self) -> None:
        """Send canvas changes to the screen, if this project is displayed."""
        try:
            self.canvas.update()
        except RuntimeError:
            pass  # Not on the page yet: drawn when its tab is opened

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

        # 2. Position nodes and draw connection lines
        self._rebuild_dependency_links()
        self._refresh_states()
        self.relayout()

    def _build_canvas_from_goal_tree(
        self, goal: Goal, x: int, y: int, parent_color: str | None = None
    ) -> None:
        if goal.view is not None:
            return

        node_color = (
            ft.Colors.AMBER
            if goal is self.project.main_goal
            else (parent_color or ft.Colors.AMBER)
        )
        self.add_goal(goal, x, y, color=node_color)

        for i, child in enumerate(goal.child_goals):
            child_color = (
                self.BRANCH_COLORS[i % len(self.BRANCH_COLORS)]
                if goal is self.project.main_goal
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
            on_delete=self.request_delete_goal,
            on_add_subgoal=self.add_subgoal,
            on_edit=self.edit_goal,
            on_done_changed=self.set_goal_done,
            on_goal_changed=self._handle_change,
            color=color,
        )
        goal.view = _view

        if goal.parent_goals and goal.parent_goals.view:
            conn = Connection(goal.parent_goals.view, _view, color=color)
            self.connections.append(conn)
            self.canvas.controls.insert(0, conn)

        self.canvas.controls.append(_view)

    def relayout(self) -> None:
        """Position every node, then resize the canvas and redraw the links."""
        self.max_reach_x = 0
        self.max_reach_y = 0
        self.auto_layout(self.project.main_goal, LAYOUT_X_0, LAYOUT_Y_0)
        self.refresh_links()
        self.update_canvas_size()

    def auto_layout(self, goal: Goal, start_x: float, start_y: float) -> float:
        """Recursively positions nodes left to right; returns the height used."""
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
            child_height = self.auto_layout(child, start_x + LAYOUT_STEP_X, current_y)
            total_subtree_height += child_height
            current_y += child_height

        # Center the parent vertically relative to its children
        if goal.view:
            goal.view.top = start_y + (total_subtree_height - LAYOUT_STEP_Y) / 2

        return total_subtree_height

    def add_subgoal(self, goal):
        n_child_goals = len(goal.child_goals)
        _goal = Goal(name=goal.next_child_name(), parent_goals=goal)
        goal.child_goals.append(_goal)

        branch_color = (
            self.BRANCH_COLORS[n_child_goals % len(self.BRANCH_COLORS)]
            if goal is self.project.main_goal
            else goal.view.main_container.bgcolor
        )

        self.add_goal(_goal, 0, 0, color=branch_color)
        self.relayout()
        self._handle_change()

    def set_goal_done(self, goal: Goal, is_done: bool) -> None:
        """Mark a goal as done or not, and show what it unblocks."""
        goal.is_done = is_done
        self._handle_change()

    def edit_goal(self, goal: Goal) -> None:
        """Open the dialog to edit the priority and dependencies of a goal."""
        show_goal_dialog(
            self.page,
            self.project.main_goal,
            goal,
            on_save=lambda priority, blockers: self.update_goal(
                goal, priority, blockers
            ),
        )

    def update_goal(self, goal: Goal, priority: float, blockers: list[Goal]) -> None:
        """Set the priority and blockers of a goal. Ignores blockers in a cycle."""
        goal.priority = priority
        goal.blocked_by = [b for b in blockers if not would_create_cycle(goal, b)]
        self._rebuild_dependency_links()
        self.refresh_links()
        self._handle_change()

    def _handle_change(self) -> None:
        """Show the new state of every goal, then notify the owner of the view."""
        self._refresh_states()
        self._update_canvas()
        if self.on_project_changed:
            self.on_project_changed()

    def _refresh_states(self) -> None:
        """One change can affect any goal: progress above it, blocked goals."""
        for goal in iter_goals(self.project.main_goal):
            if goal.view:
                goal.view.show_state(progress(goal), open_blockers(goal))

    def _rebuild_dependency_links(self) -> None:
        self.connections = [
            c for c in self.connections if not isinstance(c, DependencyLink)
        ]
        links = [
            DependencyLink(blocker.view, goal.view)
            for goal in iter_goals(self.project.main_goal)
            for blocker in goal.blocked_by
            if blocker.view and goal.view
        ]
        self.connections += links
        # First in the stack: drawn behind the nodes
        self.canvas.controls = links + [
            c for c in self.canvas.controls if not isinstance(c, DependencyLink)
        ]

    def request_delete_goal(self, goal_view: GoalView) -> None:
        """Delete a goal, asking first when it would take subgoals with it."""
        goal = goal_view.goal
        count = goal.count_descendants()
        if count == 0:
            self.delete_goal(goal_view)
            return
        confirm_deletion(
            self.page,
            title=f"Supprimer « {goal.name} » ?",
            message=f"Sous-objectifs supprimés avec lui : {count}. "
            "Cette action est irréversible.",
            on_confirm=lambda: self.delete_goal(goal_view),
        )

    def delete_goal(self, goal_view: GoalView) -> None:
        """Delete a goal and its whole subtree. The main goal cannot be deleted."""
        goal = goal_view.goal
        parent = goal.parent_goals
        if parent is None or goal not in parent.child_goals:
            return
        parent.child_goals.remove(goal)
        remove_from_dependencies(self.project.main_goal, goal)

        # Compare by identity: Flet controls with equal properties are "equal"
        removed = self._subtree_view_ids(goal)
        removed_links = {
            id(c)
            for c in self.connections
            if id(c.start_view) in removed or id(c.end_view) in removed
        }
        self.connections = [c for c in self.connections if id(c) not in removed_links]
        self.canvas.controls = [
            c
            for c in self.canvas.controls
            if id(c) not in removed and id(c) not in removed_links
        ]

        self.relayout()
        self._handle_change()

    def refresh_links(self) -> None:
        for conn in self.connections:
            conn.update_path()

    def _subtree_view_ids(self, goal: Goal) -> set[int]:
        """Return the ids of the views of a goal and all its descendants."""
        ids = {id(goal.view)}
        for child in goal.child_goals:
            ids |= self._subtree_view_ids(child)
        return ids
