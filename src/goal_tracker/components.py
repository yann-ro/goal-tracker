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
            title=ft.Text(title, max_lines=2, overflow=ft.TextOverflow.ELLIPSIS),
            content=ft.Text(message, width=380),
            actions=[
                ft.TextButton("Annuler", on_click=lambda _: page.pop_dialog()),
                ft.FilledButton(
                    "Supprimer",
                    bgcolor=ft.Colors.ERROR,
                    color=ft.Colors.ON_ERROR,
                    on_click=_confirm,
                ),
            ],
        )
    )


class InlineEditText(ft.GestureDetector):
    """
    Text that switches to a TextField on double-tap, or with start_edit().
    Calls on_save(new_value) on submit or blur; empty value cancels (restores previous).
    """

    def __init__(
        self,
        value: str,
        on_save: Callable[[str], None],
        *,
        text_size: int = 14,
        color: str = ft.Colors.ON_SURFACE,
        max_lines: int = 2,
        edit_width: int | None = None,
        max_length: int = GOAL_NAME_MAX_LENGTH,
    ):
        super().__init__(mouse_cursor=ft.MouseCursor.CLICK)
        self._value = value.strip() or ""
        self._on_save = on_save
        self._max_length = max_length

        self.text_control = ft.Text(
            value=self._value,
            weight=ft.FontWeight.W_600,
            size=text_size,
            color=color,
            max_lines=max_lines,
            overflow=ft.TextOverflow.ELLIPSIS,
            tooltip=self._value,
        )
        self.edit_control = ft.TextField(
            value=self._value,
            visible=False,
            text_size=text_size,
            color=color,
            border=ft.InputBorder.NONE,
            cursor_color=color,
            dense=True,
            content_padding=0,
            width=edit_width,
            # No max_length here: its counter does not fit in a goal node.
            # The limit is applied in _save.
            on_submit=self._save,
            on_blur=self._save,
        )

        self.content = ft.Column(
            [self.text_control, self.edit_control],
            alignment=ft.MainAxisAlignment.CENTER,
            spacing=0,
            tight=True,
        )
        self.on_double_tap = self.start_edit

    async def start_edit(self, _e: ft.ControlEvent | None = None) -> None:
        """Show the text field, with the whole name selected."""
        self.text_control.visible = False
        self.edit_control.visible = True
        self.edit_control.value = self._value
        self.edit_control.selection = ft.TextSelection(
            base_offset=0, extent_offset=len(self._value)
        )
        self.update()  # The field must be visible before it can take focus
        await self.edit_control.focus()

    def _save(self, _e: ft.ControlEvent) -> None:
        if not self.edit_control.visible:
            return
        new_value = (self.edit_control.value or "").strip()[: self._max_length]
        self.text_control.visible = True
        self.edit_control.visible = False
        if new_value and new_value != self._value:
            self._value = new_value
            self.text_control.value = new_value
            self.text_control.tooltip = new_value
            self._on_save(new_value)
        self.update()

    def show_done(self, is_done: bool, color: str) -> None:
        """Strike the text through or not. The caller updates the page."""
        self.text_control.color = color
        self.text_control.style = ft.TextStyle(
            decoration=ft.TextDecoration.LINE_THROUGH
            if is_done
            else ft.TextDecoration.NONE
        )
