"""Goal Dashboard: multi-project app with global title and project tabs."""

from __future__ import annotations

import flet as ft
from goal_tracker.project import ProjectView


def main(page: ft.Page):
    """Main function to run the application."""
    page.title = "Goal Dashboard"
    page.theme_mode = ft.ThemeMode.LIGHT

    # Global title in the app bar (not inside project content)
    page.appbar = ft.AppBar(
        title=ft.Text("Goal Dashboard", size=20, weight="bold"),
        bgcolor=ft.Colors.SURFACE_CONTAINER_HIGHEST,
        center_title=False,
    )

    projects: list[dict] = []  # {"name": str, "view": ProjectView}
    tab_row_ref = ft.Ref[ft.Row]()
    content_container_ref = ft.Ref[ft.Container]()

    def get_project_name(index: int) -> str:
        return f"Projet {index + 1}" if index >= 0 else "Projet 1"

    def build_tab(index: int, name: str, selected: bool) -> ft.Control:
        def on_tab_click(_):
            set_active(index)

        def on_close(ev):
            close_project(ev.control.data)

        close_btn = ft.IconButton(
            icon=ft.Icons.CLOSE,
            icon_size=14,
            width=28,
            height=28,
            data=index,
            on_click=on_close,
            visible=len(projects) > 1,
        )
        return ft.Container(
            content=ft.Row(
                [
                    ft.Text(name, size=13, overflow=ft.TextOverflow.ELLIPSIS),
                    close_btn,
                ],
                tight=True,
                alignment=ft.MainAxisAlignment.CENTER,
            ),
            border=ft.Border.all(1, ft.Colors.OUTLINE_VARIANT),
            border_radius=6,
            padding=ft.Padding.symmetric(horizontal=10, vertical=4),
            bgcolor=(
                ft.Colors.SURFACE_CONTAINER_HIGHEST
                if selected
                else ft.Colors.SURFACE_CONTAINER
            ),
            on_click=on_tab_click,
            data=index,
        )

    def refresh_tabs(active_index: int):
        row = tab_row_ref.current
        if not row or not projects:
            return
        row.controls = [
            build_tab(i, p["name"], i == active_index) for i, p in enumerate(projects)
        ]
        # "+" button to add project
        row.controls.append(
            ft.IconButton(
                icon=ft.Icons.ADD,
                tooltip="Nouveau projet",
                on_click=lambda _: add_project(),
            )
        )
        # Update close button visibility on all tabs
        for control in row.controls:
            if isinstance(control, ft.Container) and control.content:
                inner = control.content
                if isinstance(inner, ft.Row) and len(inner.controls) >= 2:
                    close_btn = inner.controls[1]
                    if isinstance(close_btn, ft.IconButton):
                        close_btn.visible = len(projects) > 1
        # Only update if row is already on the page
        try:
            if row.page is not None:
                row.update()
        except RuntimeError:
            # Row not yet on page, will update when added
            pass

    def set_active(index: int):
        if index < 0 or index >= len(projects):
            return
        content_container_ref.current.content = projects[index]["view"].content
        content_container_ref.current.update()
        refresh_tabs(index)

    def add_project():
        name = get_project_name(len(projects))
        view = ProjectView(name=name, page=page)
        projects.append({"name": name, "view": view})
        refresh_tabs(len(projects) - 1)
        set_active(len(projects) - 1)

    def close_project(index: int):
        if index < 0 or index >= len(projects) or len(projects) <= 1:
            return
        projects.pop(index)
        new_active = min(index, len(projects) - 1) if projects else -1
        if new_active >= 0:
            content_container_ref.current.content = projects[new_active]["view"].content
            content_container_ref.current.update()
        refresh_tabs(new_active if projects else 0)

    # First project
    first_name = get_project_name(0)
    first_view = ProjectView(name=first_name, page=page)
    projects.append({"name": first_name, "view": first_view})

    # Tabs bar (like browser tabs)
    tab_bar = ft.Row(
        ref=tab_row_ref,
        scroll=ft.ScrollMode.AUTO,
        wrap=False,
        spacing=4,
        height=44,
        vertical_alignment=ft.CrossAxisAlignment.CENTER,
    )

    # Content area: one project at a time
    content_container = ft.Container(
        ref=content_container_ref,
        content=first_view.content,
        expand=True,
    )

    page.add(
        ft.Column(
            [
                tab_bar,
                ft.Divider(height=1),
                content_container,
            ],
            expand=True,
        )
    )

    # Now that everything is on the page, initialize tabs and update canvas
    refresh_tabs(0)
    # Update the canvas now that it's on the page
    try:
        if first_view.canvas.page is not None:
            first_view.canvas.update()
    except RuntimeError:
        pass


ft.run(main=main)
