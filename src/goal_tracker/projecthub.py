"""ProjectHub: gestionnaire principal des onglets et de la navigation."""

import flet as ft
from .project import ProjectView


class ProjectHub:
    """Gestionnaire principal des onglets et de la navigation."""

    def __init__(self, page: ft.Page):
        self.page = page
        self.projects: list[dict] = []  # Liste de dictionnaires ou objets
        self.active_index = 0

        # Références pour mise à jour dynamique
        self.tab_row = ft.Row(
            scroll=ft.ScrollMode.AUTO,
            spacing=4,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
        )
        self.content_container = ft.Container(expand=True)

        self._setup_page()
        self.add_project()  # Ajoute le premier projet par défaut

    def _setup_page(self):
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

    def build_tab_ui(self, index: int, name: str, is_selected: bool):
        """Construit l'interface d'un onglet avec édition au double-clic."""
        project = self.projects[index]

        # Récupérer ou créer les contrôles d'édition
        if "tab_text_control" not in project:
            # Text control pour l'affichage
            text_control = ft.Text(
                name,
                size=13,
                weight="bold" if is_selected else "normal",
            )

            # TextField pour l'édition (caché par défaut)
            edit_control = ft.TextField(
                value=name,
                visible=False,
                text_size=13,
                border=ft.InputBorder.NONE,
                content_padding=ft.Padding.symmetric(horizontal=5, vertical=2),
                on_submit=lambda _, idx=index: self.save_project_name(idx),
                on_blur=lambda _, idx=index: self.save_project_name(idx),
            )

            # Stocker les références dans le projet
            project["tab_text_control"] = text_control
            project["tab_edit_control"] = edit_control
        else:
            # Réutiliser les contrôles existants et mettre à jour leur état
            text_control = project["tab_text_control"]
            edit_control = project["tab_edit_control"]
            # Mettre à jour les callbacks pour s'assurer qu'ils pointent vers le bon index
            edit_control.on_submit = lambda _, idx=index: self.save_project_name(idx)
            edit_control.on_blur = lambda _, idx=index: self.save_project_name(idx)
            # Mettre à jour seulement si on n'est pas en mode édition
            if not edit_control.visible:
                text_control.value = name
            text_control.weight = "bold" if is_selected else "normal"
            if not edit_control.visible:
                edit_control.value = name

        # Container avec Text et TextField superposés
        text_container = ft.Container(
            content=ft.Column(
                [text_control, edit_control],
                spacing=0,
                tight=True,
            ),
            padding=ft.Padding.all(5),
            on_click=lambda _: self.set_active(index),
        )

        # GestureDetector pour capturer le double-clic
        def enable_edit(_):
            text_control.visible = False
            edit_control.visible = True
            edit_control.focus()
            self.page.update()

        click_detector = ft.GestureDetector(
            content=text_container,
            on_double_tap=enable_edit,
            mouse_cursor=ft.MouseCursor.CLICK,
        )

        bg_color = (
            ft.Colors.SURFACE_CONTAINER_HIGHEST
            if is_selected
            else ft.Colors.SURFACE_CONTAINER
        )

        return ft.Container(
            content=ft.Row(
                [
                    click_detector,  # Notre détecteur de double-clic
                    ft.IconButton(
                        icon=ft.Icons.CLOSE,
                        icon_size=14,
                        width=28,
                        height=28,
                        visible=len(self.projects) > 1,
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

    def refresh_ui(self):
        """Reconstruit la barre d'onglets et met à jour le contenu."""
        # Mise à jour des onglets (en préservant les contrôles existants)
        self.tab_row.controls = [
            self.build_tab_ui(i, p["name"], i == self.active_index)
            for i, p in enumerate(self.projects)
        ]

        # Bouton "+"
        self.tab_row.controls.append(
            ft.IconButton(ft.Icons.ADD, on_click=lambda _: self.add_project())
        )

        # Mise à jour du contenu central
        if self.projects:
            self.content_container.content = self.projects[self.active_index][
                "view"
            ].content

        self.page.update()

    def add_project(self):
        """Logique d'ajout d'un nouveau projet."""
        new_index = len(self.projects)
        name = f"Projet {new_index + 1}"
        view = ProjectView(name=name, page=self.page)

        self.projects.append({"name": name, "view": view})
        self.active_index = new_index
        self.refresh_ui()

    def set_active(self, index: int):
        """Change l'onglet actif."""
        self.active_index = index
        self.refresh_ui()

    def close_project(self, index: int):
        """Ferme un onglet et recalcule l'index actif."""
        if len(self.projects) <= 1:
            return

        self.projects.pop(index)
        if self.active_index >= len(self.projects):
            self.active_index = len(self.projects) - 1

        self.refresh_ui()

    def save_project_name(self, index: int):
        """Sauvegarde le nouveau nom du projet et bascule vers l'affichage."""
        if index < 0 or index >= len(self.projects):
            return

        project = self.projects[index]
        edit_control = project.get("tab_edit_control")
        text_control = project.get("tab_text_control")

        if not edit_control or not text_control:
            return

        if edit_control.visible and edit_control.value.strip():
            new_name = edit_control.value.strip()
            project["name"] = new_name
            # Mettre à jour aussi le nom dans ProjectView et Project
            project["view"].name = new_name
            project["view"].project.name = new_name

            # Bascule vers l'affichage
            text_control.value = new_name
            text_control.visible = True
            edit_control.visible = False

            # Mettre à jour seulement les contrôles sans reconstruire toute l'UI
            self.page.update()
        else:
            # Annuler l'édition si vide
            edit_control.value = text_control.value
            text_control.visible = True
            edit_control.visible = False
            self.page.update()
