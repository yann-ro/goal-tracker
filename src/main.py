import flet as ft
from goal_tracker import ProjectHub


def main(page: ft.Page):
    """Entry point for the Flet app."""
    ProjectHub(page)


ft.app(target=main)
