"""ProjectHub: gestionnaire principal des onglets et de la navigation."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

import flet as ft

from .components import InlineEditText, confirm_deletion
from .constants import PROJECT_NAME_MAX_LENGTH
from .project import Project, ProjectView
from .storage import CorruptStorageError, load_projects, save_projects


def _validate_project_name(name: str) -> str:
    """Return trimmed name, capped at max length; empty becomes default."""
    s = (name or "").strip()[:PROJECT_NAME_MAX_LENGTH]
    return s if s else "Sans titre"


@dataclass(eq=False)
class ProjectTab:
    """An open project: its model, its view and its tab label."""

    project: Project
    view: ProjectView
    label: InlineEditText


class ProjectHub:
    """Gestionnaire principal des onglets et de la navigation."""

    def __init__(self, page: ft.Page) -> None:
        self.page = page
        self._items: list[ProjectTab] = []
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
        self.page.on_resize = self._handle_resize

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
        warning = None
        try:
            loaded = load_projects()
        except CorruptStorageError as e:
            loaded = []
            warning = (
                "Le fichier de projets est illisible. "
                f"Il a été conservé ici : {e.backup_path}"
            )
        for project in loaded:
            self._add_tab(project)
        if not loaded:
            self._add_tab(Project(name="Projet 1"))
            # Save only when creating default (not when loading existing)
            self._save()
        self.active_index = 0
        self.refresh_ui()
        if warning:
            self._show_message(warning)

    def _add_tab(self, project: Project) -> None:
        """Append one project and set it active. Does not refresh UI."""
        self._items.append(
            ProjectTab(
                project=project,
                view=ProjectView(
                    project=project,
                    page=self.page,
                    on_project_changed=self._save,
                ),
                label=InlineEditText(
                    value=project.name,
                    on_save=self._on_tab_name_save(project),
                    text_size=13,
                    text_align=ft.TextAlign.LEFT,
                    max_length=PROJECT_NAME_MAX_LENGTH,
                ),
            )
        )
        self.active_index = len(self._items) - 1

    def _save(self) -> None:
        """Persist current projects to disk."""
        try:
            save_projects([item.project for item in self._items])
        except OSError as e:
            self._show_message(f"Échec de la sauvegarde : {e}")

    def _show_message(self, text: str) -> None:
        self.page.show_dialog(ft.SnackBar(content=ft.Text(text)))

    def _handle_resize(self, _e: ft.PageResizeEvent) -> None:
        """Only the visible project follows the window; others do when opened."""
        self._items[self.active_index].view.update_canvas_size()

    def build_tab_ui(self, index: int, is_selected: bool) -> ft.Control:
        """Construit l'interface d'un onglet avec InlineEditText (édition au double-clic)."""
        item = self._items[index]
        item.label.text_control.weight = "bold" if is_selected else "normal"

        tab_content = ft.Container(
            content=item.label,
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
                        on_click=lambda _: self.request_close_project(index),
                    ),
                ],
                tight=True,
                spacing=0,
            ),
            border=ft.Border.all(1, ft.Colors.OUTLINE_VARIANT),
            border_radius=ft.BorderRadius.only(top_left=6, top_right=6),
            padding=ft.Padding.symmetric(horizontal=5, vertical=2),
            bgcolor=bg_color,
        )

    def _on_tab_name_save(self, project: Project) -> Callable[[str], None]:
        """Return callback that updates project name and persists."""

        def _save(new_name: str) -> None:
            project.name = _validate_project_name(new_name)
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
            view = self._items[self.active_index].view
            view.update_canvas_size()
            self.content_container.content = view.content
        self.page.update()

    def add_project(self) -> None:
        """Ajoute un nouveau projet et rafraîchit l'UI."""
        used = {item.project.name for item in self._items}
        n = len(self._items) + 1
        while f"Projet {n}" in used:
            n += 1
        self._add_tab(Project(name=f"Projet {n}"))
        self._save()
        self.refresh_ui()

    def set_active(self, index: int) -> None:
        """Change l'onglet actif."""
        if index < 0 or index >= len(self._items):
            return
        self.active_index = index
        self.refresh_ui()

    def request_close_project(self, index: int) -> None:
        """Demande confirmation : fermer un onglet supprime le projet."""
        item = self._items[index]

        def _close() -> None:
            if item in self._items:
                self.close_project(self._items.index(item))

        confirm_deletion(
            self.page,
            title=f"Supprimer « {item.project.name} » ?",
            message="Fermer cet onglet supprime le projet et tous ses objectifs. "
            "Cette action est irréversible.",
            on_confirm=_close,
        )

    def close_project(self, index: int) -> None:
        """Ferme un onglet et recalcule l'index actif."""
        if len(self._items) <= 1:
            return
        self._items.pop(index)
        if index < self.active_index or self.active_index >= len(self._items):
            self.active_index -= 1
        self._save()
        self.refresh_ui()
