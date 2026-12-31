"""Dialog to edit the priority and the dependencies of a goal."""

from __future__ import annotations

from collections.abc import Callable

import flet as ft

from .goal import Goal
from .graph import goal_path, iter_ancestors, iter_goals, would_create_cycle

PRIORITIES = ((1.0, "Haute"), (0.0, "Normale"), (-1.0, "Basse"))
# Number of goals from which the list gets a search field
SEARCH_THRESHOLD = 6
DIALOG_WIDTH = 460


def show_goal_dialog(
    page: ft.Page, root: Goal, goal: Goal, on_save: Callable[[float, list[Goal]], None]
) -> None:
    """Edit a goal. on_save receives the new priority and the new blockers."""
    priority = ft.RadioGroup(
        content=ft.Row(
            [ft.Radio(value=str(value), label=label) for value, label in PRIORITIES]
        ),
        value=str(goal.priority),
    )

    # A goal already waits for its subgoals, and its ancestors wait for it
    family = {*iter_goals(goal), *iter_ancestors(goal)}
    boxes: list[tuple[Goal, ft.Checkbox]] = []
    for candidate in iter_goals(root):
        if candidate in family:
            continue
        cyclic = would_create_cycle(goal, candidate)
        label = goal_path(candidate)
        boxes.append(
            (
                candidate,
                ft.Checkbox(
                    label=f"{label} (créerait un cycle)" if cyclic else label,
                    value=candidate in goal.blocked_by,
                    disabled=cyclic,
                ),
            )
        )

    def _filter(_e: ft.ControlEvent) -> None:
        words = (search.value or "").casefold()
        for candidate, checkbox in boxes:
            checkbox.visible = words in goal_path(candidate).casefold()
        blockers.update()

    search = ft.TextField(
        hint_text="Rechercher un objectif",
        prefix_icon=ft.Icons.SEARCH,
        dense=True,
        width=DIALOG_WIDTH,
        border_radius=8,
        border_color=ft.Colors.OUTLINE_VARIANT,
        on_change=_filter,
        visible=len(boxes) > SEARCH_THRESHOLD,
    )
    blockers = ft.Column(
        [checkbox for _, checkbox in boxes]
        or [ft.Text("Aucun autre objectif ne peut bloquer celui-ci.")],
        spacing=0,
        scroll=ft.ScrollMode.AUTO,
        expand=True,
    )

    def _save(_e: ft.ControlEvent) -> None:
        page.pop_dialog()
        on_save(
            float(priority.value or 0), [g for g, checkbox in boxes if checkbox.value]
        )

    page.show_dialog(
        ft.AlertDialog(
            title=ft.Text(goal.name, max_lines=2, overflow=ft.TextOverflow.ELLIPSIS),
            content=ft.Column(
                [
                    ft.Text("Priorité", weight=ft.FontWeight.W_600),
                    priority,
                    ft.Text("Bloqué par", weight=ft.FontWeight.W_600),
                    search,
                    blockers,
                ],
                width=DIALOG_WIDTH,
                height=380,
            ),
            actions=[
                ft.TextButton("Annuler", on_click=lambda _: page.pop_dialog()),
                ft.FilledButton("Enregistrer", on_click=_save),
            ],
        )
    )
