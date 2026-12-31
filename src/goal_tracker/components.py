"""Reusable UI components."""

from __future__ import annotations

from collections.abc import Callable

import flet as ft

from .constants import GOAL_NAME_MAX_LENGTH


def confirm_deletion(
    page: ft.Page, title: str, message: str, on_confirm: Callable[[], None]
) -> None:
    """Ask before a deletion that cannot be undone."""

    def _confirm(_e: ft.ControlEvent) -> None:
        page.pop_dialog()
        on_confirm()

    page.show_dialog(
        ft.AlertDialog(
            modal=True,
            title=ft.Text(title),
            content=ft.Text(message),
            actions=[
                ft.TextButton("Annuler", on_click=lambda _: page.pop_dialog()),
                ft.TextButton("Supprimer", on_click=_confirm),
            ],
        )
    )


class InlineEditText(ft.GestureDetector):
    """
    Text that switches to a TextField on double-tap.
    Calls on_save(new_value) on submit or blur; empty value cancels (restores previous).
    """

    def __init__(
        self,
        value: str,
        on_save: Callable[[str], None],
        *,
        text_size: int = 14,
        weight: str = "bold",
        text_align: ft.TextAlign = ft.TextAlign.CENTER,
        max_length: int = GOAL_NAME_MAX_LENGTH,
    ):
        super().__init__(mouse_cursor=ft.MouseCursor.CLICK)
        self._value = value.strip() or ""
        self._on_save = on_save
        self._text_size = text_size
        self._weight = weight
        self._text_align = text_align
        self._max_length = max_length

        self.text_control = ft.Text(
            value=self._value,
            weight=weight,
            text_align=text_align,
            size=text_size,
            max_lines=2,
            overflow=ft.TextOverflow.ELLIPSIS,
            tooltip=self._value,
        )
        self.edit_control = ft.TextField(
            value=self._value,
            visible=False,
            text_size=text_size,
            text_align=text_align,
            border=ft.InputBorder.NONE,
            cursor_color=ft.Colors.BLACK,
            # No max_length here: its counter does not fit in a goal node.
            # The limit is applied in _save.
            on_submit=self._save,
            on_blur=self._save,
        )

        self.content = ft.Container(
            content=ft.Column(
                [self.text_control, self.edit_control],
                alignment=ft.MainAxisAlignment.CENTER,
                horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                spacing=0,
                tight=True,
            ),
            alignment=ft.Alignment.CENTER,
            expand=True,
        )
        self.on_double_tap = self._enable_edit

    async def _enable_edit(self, _e: ft.ControlEvent) -> None:
        self.text_control.visible = False
        self.edit_control.visible = True
        self.edit_control.value = self._value
        self.update()  # The field must be visible before it can take focus
        await self.edit_control.focus()

    def _save(self, _e: ft.ControlEvent) -> None:
        if not self.edit_control.visible:
            return
        new_value = (self.edit_control.value or "").strip()[: self._max_length]
        if new_value:
            self._value = new_value
            self._on_save(new_value)
        self.text_control.value = self._value
        self.text_control.tooltip = self._value
        self.text_control.visible = True
        self.edit_control.visible = False
        self.update()

    def set_strikethrough(self, enabled: bool) -> None:
        """Strike the text through or not. The caller updates the page."""
        self.text_control.style = ft.TextStyle(
            decoration=ft.TextDecoration.LINE_THROUGH
            if enabled
            else ft.TextDecoration.NONE
        )
