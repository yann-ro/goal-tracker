from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field

import flet as ft

from .components import confirm_deletion
from .constants import (
    ADD_BUTTON_SIZE,
    GOAL_NODE_HEIGHT,
    GOAL_NODE_WIDTH,
    HINT_HEIGHT,
    LAYOUT_STEP_X,
    LAYOUT_STEP_Y,
    LAYOUT_X_0,
    LAYOUT_Y_0,
    MAX_ZOOM,
    MIN_ZOOM,
    TOP_BAR_HEIGHT,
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
from .theme import BRANCH_COLORS


@dataclass
class Project:
    """Single source of truth for project data (name, goals)."""

    name: str = ""
    description: str = ""
    main_goal: Goal = field(default_factory=lambda: Goal(name="Mon objectif"))


class ProjectView:
    """Graph of a project."""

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
        """Make the canvas fit the tree."""
        self.canvas.width = self.max_reach_x
        self.canvas.height = self.max_reach_y
        self.hint.visible = not self.project.main_goal.child_goals
        if self.hint.visible:
            self.canvas.height += HINT_HEIGHT
        self._update_canvas()

    def _update_canvas(self) -> None:
        """Send canvas changes to the screen, if this project is displayed."""
        try:
            self.canvas.update()
        except RuntimeError:
            pass  # Not on the page yet: drawn when its tab is opened

    def init_page(self) -> None:
        """Build the graph, in an area to drag and zoom."""
        self.viewer = ft.InteractiveViewer(
            content=self.canvas,
            constrained=False,
            boundary_margin=ft.Margin.all(2000),
            min_scale=MIN_ZOOM,
            max_scale=MAX_ZOOM,
            expand=True,
        )
        self.hint = ft.Text(
            "Double-cliquez sur l'objectif pour le renommer, "
            "puis sur + pour le décomposer.",
            color=ft.Colors.ON_SURFACE_VARIANT,
            left=LAYOUT_X_0,
            top=LAYOUT_Y_0 + GOAL_NODE_HEIGHT + 16,
            width=GOAL_NODE_WIDTH,
        )
        self.canvas.controls.append(self.hint)
        self.content = ft.Stack(
            [
                ft.Container(self.viewer, left=0, top=0, right=0, bottom=0),
                ft.Container(self._build_zoom_bar(), left=16, bottom=16),
            ],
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

    def _build_zoom_bar(self) -> ft.Control:
        def _button(icon: ft.IconData, tooltip: str, on_click) -> ft.IconButton:
            return ft.IconButton(
                icon=icon,
                icon_size=18,
                icon_color=ft.Colors.ON_SURFACE_VARIANT,
                tooltip=tooltip,
                on_click=on_click,
            )

        async def _zoom_in(_e: ft.ControlEvent) -> None:
            await self.viewer.zoom(1.25)

        async def _zoom_out(_e: ft.ControlEvent) -> None:
            await self.viewer.zoom(0.8)

        async def _fit(_e: ft.ControlEvent) -> None:
            await self.fit_to_screen()

        return ft.Container(
            ft.Row(
                [
                    _button(ft.Icons.REMOVE, "Dézoomer", _zoom_out),
                    _button(ft.Icons.ADD, "Zoomer", _zoom_in),
                    _button(ft.Icons.FIT_SCREEN, "Voir tout le graphe", _fit),
                ],
                spacing=0,
                tight=True,
            ),
            bgcolor=ft.Colors.SURFACE_CONTAINER_LOWEST,
            border=ft.Border.all(1, ft.Colors.OUTLINE_VARIANT),
            border_radius=10,
        )

    def fit_scale(self) -> float:
        """Return the zoom that shows the whole graph, without enlarging it."""
        width = (self.page.width or 1000) - self.side_panel_width
        height = (self.page.height or 800) - TOP_BAR_HEIGHT
        scale = min(width / self.max_reach_x, height / self.max_reach_y, 1)
        return max(scale, MIN_ZOOM)

    async def fit_to_screen(self) -> None:
        """Go back to the start of the graph and show as much of it as possible."""
        await self.viewer.reset()
        scale = self.fit_scale()
        if scale < 1:
            await self.viewer.zoom(scale)

    def _build_canvas_from_goal_tree(
        self, goal: Goal, x: int, y: int, parent_color: str | None = None
    ) -> None:
        if goal.view is not None:
            return

        node_color = (
            ft.Colors.PRIMARY
            if goal is self.project.main_goal
            else (parent_color or ft.Colors.PRIMARY)
        )
        self.add_goal(goal, x, y, color=node_color)

        for i, child in enumerate(goal.child_goals):
            child_color = (
                BRANCH_COLORS[i % len(BRANCH_COLORS)]
                if goal is self.project.main_goal
                else node_color
            )
            self._build_canvas_from_goal_tree(child, 0, 0, parent_color=child_color)

    def add_goal(
        self, goal: Goal, x: int, y: int, color: str = ft.Colors.PRIMARY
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
            self.max_reach_x = max(
                self.max_reach_x,
                start_x + GOAL_NODE_WIDTH + ADD_BUTTON_SIZE + LAYOUT_X_0,
            )
            self.max_reach_y = max(
                self.max_reach_y, start_y + GOAL_NODE_HEIGHT + LAYOUT_Y_0
            )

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
            BRANCH_COLORS[n_child_goals % len(BRANCH_COLORS)]
            if goal is self.project.main_goal
            else goal.view.color
        )

        self.add_goal(_goal, 0, 0, color=branch_color)
        self.relayout()
        self._handle_change()
        # Name it right away
        if _goal.view:
            self.page.run_task(_goal.view.inline_label.start_edit)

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
