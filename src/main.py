import flet as ft
from goal_tracker.project import ProjectView


def main(page: ft.Page):
    page.title = "Goal Dashboard"
    page.theme_mode = ft.ThemeMode.LIGHT

    _ = ProjectView(page.title, page)


ft.app(target=main)
