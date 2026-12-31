import flet as ft
from flet.utils import is_pyodide

from goal_tracker import ProjectHub
from goal_tracker.browser_storage import BrowserStorage


async def main(page: ft.Page):
    """Entry point for the Flet app."""
    if is_pyodide():
        browser_storage = BrowserStorage(ft.SharedPreferences())
        await browser_storage.restore()
        ProjectHub(page, copy_saved_files=browser_storage.persist)
    else:
        ProjectHub(page)


ft.run(main)
