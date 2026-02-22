"""ProjectHub: gestionnaire principal des onglets et de la navigation."""

from __future__ import annotations

import flet as ft

from .constants import PROJECT_NAME_MAX_LENGTH
from .components import InlineEditText
from .project import Project, ProjectView
from .storage import load_projects, save_projects


def _validate_project_name(name: str) -> str:
    """Return trimmed name, capped at max length; empty becomes default."""
    s = (name or "").strip()[:PROJECT_NAME_MAX_LENGTH]
    return s if s else "Sans titre"


class ProjectHub:
    """Gestionnaire principal des onglets et de la navigation."""

    def __init__(self, page: ft.Page) -> None:
        self.page = page
        # Items: {"project": Project, "view": ProjectView}; project is single source of truth
        self._items: list[dict] = []
        # Tab label controls by index (InlineEditText), for refresh without losing edit state
        self._tab_inline_edits: list[InlineEditText | None] = []
        self.active_index = 0

        self.tab_row = ft.Row(
            scroll=ft.ScrollMode.AUTO,
            spacing=4,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
        )
        self.content_container = ft.Container(expand=True)

        self._setup_page()
        self._load_or_create_default()

    def _setup_page(self) -> None:
        """Configure l'apparence initiale de la page."""
        self.page.title = "Project Hub - Goal Dashboard"
        self.page.theme_mode = ft.ThemeMode.LIGHT

        self.page.appbar = ft.AppBar(
            title=ft.Text("Project Hub", size=20, weight="bold"),
            bgcolor=ft.Colors.SURFACE_CONTAINER_HIGHEST,
        )

        self.page.add(
            ft.Column(
                [
                    self.tab_row,
                    ft.Divider(height=1, thickness=1),
                    self.content_container,
                ],
                expand=True,
            )
        )

    def _load_or_create_default(self) -> None:
        """Load projects from storage or create one default project."""
        loaded = load_projects()
        if loaded:
            for project in loaded:
                view = ProjectView(
                    project=project,
                    page=self.page,
                    on_project_changed=self._save,
                )
                self._items.append({"project": project, "view": view})
                self._tab_inline_edits.append(None)
            self.active_index = 0
        else:
            self._add_project_model("Projet 1")
            # Save only when creating default (not when loading existing)
            self._save()
        self.refresh_ui()

    def _add_project_model(self, name: str) -> None:
        """Append one project (model + view) and set active. Does not refresh UI."""
        project = Project(name=_validate_project_name(name))
        view = ProjectView(
            project=project,
            page=self.page,
            on_project_changed=self._save,
        )
        self._items.append({"project": project, "view": view})
        self._tab_inline_edits.append(None)
        self.active_index = len(self._items) - 1

    def _save(self) -> None:
        """Persist current projects to disk."""
        projects = [item["project"] for item in self._items]
        save_projects(projects)

    def build_tab_ui(self, index: int, is_selected: bool) -> ft.Control:
        """Construit l'interface d'un onglet avec InlineEditText (édition au double-clic)."""
        item = self._items[index]
        project = item["project"]
        name = project.name

        # Reuse or create InlineEditText for this tab
        while len(self._tab_inline_edits) <= index:
            self._tab_inline_edits.append(None)
        inline_edit = self._tab_inline_edits[index]
        if inline_edit is None:
            inline_edit = InlineEditText(
                value=name,
                on_save=self._on_tab_name_save(index),
                text_size=13,
                weight="bold" if is_selected else "normal",
                text_align=ft.TextAlign.LEFT,
                max_length=PROJECT_NAME_MAX_LENGTH,
            )
            self._tab_inline_edits[index] = inline_edit
        else:
            inline_edit.set_value(name)
            inline_edit.text_control.weight = "bold" if is_selected else "normal"

        tab_content = ft.Container(
            content=inline_edit,
            padding=ft.Padding.all(5),
            on_click=lambda _: self.set_active(index),
        )

        bg_color = (
            ft.Colors.SURFACE_CONTAINER_HIGHEST
            if is_selected
            else ft.Colors.SURFACE_CONTAINER
        )

        return ft.Container(
            content=ft.Row(
                [
                    tab_content,
                    ft.IconButton(
                        icon=ft.Icons.CLOSE,
                        icon_size=14,
                        width=28,
                        height=28,
                        visible=len(self._items) > 1,
                        on_click=lambda _: self.close_project(index),
                    ),
                ],
                tight=True,
                spacing=0,
            ),
            border=ft.Border.all(1, ft.Colors.OUTLINE_VARIANT),
            border_radius=ft.border_radius.only(top_left=6, top_right=6),
            padding=ft.Padding.symmetric(horizontal=5, vertical=2),
            bgcolor=bg_color,
        )

    def _on_tab_name_save(self, index: int):
        """Return callback that updates project name and persists."""

        def _save(new_name: str) -> None:
            if index < 0 or index >= len(self._items):
                return
            self._items[index]["project"].name = _validate_project_name(new_name)
            self._save()
            self.page.update()

        return _save

    def refresh_ui(self) -> None:
        """Reconstruit la barre d'onglets et met à jour le contenu."""
        self.tab_row.controls = [
            self.build_tab_ui(i, i == self.active_index)
            for i in range(len(self._items))
        ]
        self.tab_row.controls.append(
            ft.IconButton(ft.Icons.ADD, on_click=lambda _: self.add_project())
        )
        if self._items:
            self.content_container.content = self._items[self.active_index][
                "view"
            ].content
        self.page.update()

    def add_project(self) -> None:
        """Ajoute un nouveau projet et rafraîchit l'UI."""
        new_index = len(self._items)
        name = f"Projet {new_index + 1}"
        self._add_project_model(name)
        self._save()
        self.refresh_ui()

    def set_active(self, index: int) -> None:
        """Change l'onglet actif."""
        if index < 0 or index >= len(self._items):
            return
        self.active_index = index
        self.refresh_ui()

    def close_project(self, index: int) -> None:
        """Ferme un onglet et recalcule l'index actif."""
        if len(self._items) <= 1:
            return
        self._items.pop(index)
        self._tab_inline_edits.pop(index)
        if self.active_index >= len(self._items):
            self.active_index = len(self._items) - 1
        self._save()
        self.refresh_ui()
