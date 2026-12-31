"""ProjectHub: gestionnaire principal des onglets et de la navigation."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import dataclass

import flet as ft

from .components import InlineEditText, confirm_deletion
from .constants import (
    NARROW_WIDTH,
    NEXT_ACTIONS_WIDTH,
    PROJECT_NAME_MAX_LENGTH,
    TOP_BAR_HEIGHT,
)
from .next_actions import NextActionsPanel
from .project import Project, ProjectView
from .storage import (
    CorruptStorageError,
    load_dark_mode,
    load_projects,
    save_dark_mode,
    save_projects,
)
from .theme import DARK_THEME, LIGHT_THEME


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

    def __init__(
        self,
        page: ft.Page,
        copy_saved_files: Callable[[], Awaitable[None]] | None = None,
    ) -> None:
        """copy_saved_files is called after each save, where files do not last."""
        self.page = page
        self._copy_saved_files = copy_saved_files
        self._items: list[ProjectTab] = []
        self.active_index = 0

        self.tab_row = ft.Row(
            scroll=ft.ScrollMode.AUTO,
            spacing=4,
            expand=True,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
        )
        self.content_container = ft.Container(expand=True)
        self.next_actions = NextActionsPanel()
        self.next_actions_label = ft.Text("À faire")
        self.next_actions_button = ft.TextButton(
            content=ft.Row(
                [ft.Icon(ft.Icons.CHECKLIST, size=20), self.next_actions_label],
                tight=True,
            ),
            tooltip="Que faire maintenant ?",
            on_click=lambda _: self.toggle_next_actions(),
        )
        self.theme_button = ft.IconButton(
            icon_size=20,
            icon_color=ft.Colors.ON_SURFACE_VARIANT,
            on_click=lambda _: self.toggle_dark_mode(),
        )

        self._setup_page()
        self._load_or_create_default()

    def _setup_page(self) -> None:
        """Configure l'apparence initiale de la page."""
        self.page.title = "Goal Tracker"
        self.page.theme = LIGHT_THEME
        self.page.dark_theme = DARK_THEME
        dark_mode = load_dark_mode()
        if dark_mode is None:
            self.page.theme_mode = ft.ThemeMode.SYSTEM
        else:
            self._set_dark_mode(dark_mode)
        self.page.padding = 0
        self.page.spacing = 0
        self.page.on_resize = self._handle_resize

        top_bar = ft.Container(
            ft.Row(
                [
                    ft.Icon(ft.Icons.ACCOUNT_TREE, color=ft.Colors.PRIMARY, size=22),
                    self.tab_row,
                    self.next_actions_button,
                    self.theme_button,
                ],
                spacing=12,
            ),
            height=TOP_BAR_HEIGHT,
            padding=ft.Padding.symmetric(horizontal=16),
            bgcolor=ft.Colors.SURFACE_CONTAINER_LOWEST,
            border=ft.Border.only(bottom=ft.BorderSide(1, ft.Colors.OUTLINE_VARIANT)),
        )
        self.page.add(
            ft.Column(
                [
                    top_bar,
                    ft.Row(
                        [self.content_container, self.next_actions],
                        expand=True,
                        spacing=0,
                        vertical_alignment=ft.CrossAxisAlignment.STRETCH,
                    ),
                ],
                expand=True,
                spacing=0,
            )
        )

    def _is_dark(self) -> bool:
        if self.page.theme_mode == ft.ThemeMode.SYSTEM:
            return self.page.platform_brightness == ft.Brightness.DARK
        return self.page.theme_mode == ft.ThemeMode.DARK

    def _set_dark_mode(self, dark_mode: bool) -> None:
        self.page.theme_mode = ft.ThemeMode.DARK if dark_mode else ft.ThemeMode.LIGHT

    def toggle_dark_mode(self) -> None:
        """Passe du thème clair au thème sombre, et inversement."""
        dark_mode = not self._is_dark()
        self._set_dark_mode(dark_mode)
        try:
            save_dark_mode(dark_mode)
        except OSError as e:
            self._show_message(f"Le thème n'a pas pu être enregistré : {e}")
        self._start_copy()
        self.refresh_ui()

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
                    on_project_changed=self._handle_project_change,
                ),
                label=InlineEditText(
                    value=project.name,
                    on_save=self._on_tab_name_save(project),
                    text_size=13,
                    max_lines=1,
                    edit_width=160,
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
        self._start_copy()

    def _start_copy(self) -> None:
        if self._copy_saved_files is not None:
            self.page.run_task(self._copy_or_warn, self._copy_saved_files)

    async def _copy_or_warn(self, copy: Callable[[], Awaitable[None]]) -> None:
        try:
            await copy()
        except Exception as e:  # noqa: BLE001 - whatever the browser reports
            self._show_message(f"Échec de la sauvegarde dans le navigateur : {e}")

    def _handle_project_change(self) -> None:
        self._save()
        if self.next_actions.visible:
            self.next_actions.show_project(self._items[self.active_index].view)
            self.page.update()

    def toggle_next_actions(self) -> None:
        """Affiche ou masque le panneau « Que faire maintenant ? »."""
        self.next_actions.visible = not self.next_actions.visible
        self.refresh_ui()

    def _show_message(self, text: str) -> None:
        self.page.show_dialog(ft.SnackBar(content=ft.Text(text)))

    def _handle_resize(self, _e: ft.PageResizeEvent) -> None:
        self._fit_window()
        self.page.update()

    def _fit_window(self) -> None:
        """Adapt the layout to the window. On a phone, one area shows at a time."""
        is_narrow = (self.page.width or 1000) < NARROW_WIDTH
        is_open = self.next_actions.visible
        self.content_container.visible = not (is_open and is_narrow)
        self.next_actions.expand = is_narrow
        self.next_actions_label.visible = not is_narrow
        self.next_actions_button.style = ft.ButtonStyle(
            bgcolor=ft.Colors.SECONDARY_CONTAINER if is_open else None
        )
        self._items[self.active_index].view.side_panel_width = (
            NEXT_ACTIONS_WIDTH if is_open and not is_narrow else 0
        )

    def build_tab_ui(self, index: int, is_selected: bool) -> ft.Control:
        """Construit l'interface d'un onglet avec InlineEditText (édition au double-clic)."""
        item = self._items[index]
        item.label.text_control.color = (
            ft.Colors.ON_SECONDARY_CONTAINER
            if is_selected
            else ft.Colors.ON_SURFACE_VARIANT
        )

        return ft.Container(
            content=ft.Row(
                [
                    item.label,
                    ft.IconButton(
                        icon=ft.Icons.CLOSE,
                        icon_size=14,
                        icon_color=ft.Colors.ON_SECONDARY_CONTAINER,
                        width=24,
                        height=24,
                        padding=0,
                        tooltip="Supprimer le projet",
                        visible=is_selected and len(self._items) > 1,
                        on_click=lambda _: self.request_close_project(index),
                    ),
                ],
                tight=True,
                spacing=6,
            ),
            height=36,
            padding=ft.Padding.symmetric(horizontal=12),
            border_radius=8,
            bgcolor=ft.Colors.SECONDARY_CONTAINER if is_selected else None,
            ink=not is_selected,
            on_click=lambda _: self.set_active(index),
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
            ft.IconButton(
                ft.Icons.ADD,
                icon_size=20,
                icon_color=ft.Colors.ON_SURFACE_VARIANT,
                tooltip="Nouveau projet",
                on_click=lambda _: self.add_project(),
            )
        )
        is_dark = self._is_dark()
        self.theme_button.icon = ft.Icons.LIGHT_MODE if is_dark else ft.Icons.DARK_MODE
        self.theme_button.tooltip = "Thème clair" if is_dark else "Thème sombre"
        if self._items:
            view = self._items[self.active_index].view
            self._fit_window()
            self.content_container.content = view.content
            if self.next_actions.visible:
                self.next_actions.show_project(view)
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
