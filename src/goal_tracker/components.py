"""Reusable UI components."""

from __future__ import annotations

from typing import Callable

import flet as ft

from .constants import GOAL_NAME_MAX_LENGTH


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
        )
        self.edit_control = ft.TextField(
            value=self._value,
            visible=False,
            text_size=text_size,
            text_align=text_align,
            border=ft.InputBorder.NONE,
            cursor_color=ft.Colors.BLACK,
            max_length=max_length,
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

    def _enable_edit(self, _e: ft.ControlEvent) -> None:
        self.text_control.visible = False
        self.edit_control.visible = True
        self.edit_control.value = self._value
        self.edit_control.focus()
        self.update()

    def _save(self, _e: ft.ControlEvent) -> None:
        if not self.edit_control.visible:
            return
        new_value = (self.edit_control.value or "").strip()
        if new_value:
            self._value = new_value
            self._on_save(new_value)
        self.text_control.value = self._value
        self.text_control.visible = True
        self.edit_control.visible = False
        self.update()

    def set_value(self, value: str) -> None:
        """Update displayed value (e.g. after external change)."""
        self._value = (value or "").strip()
        self.text_control.value = self._value
        if self.edit_control.visible:
            self.edit_control.value = self._value
        self.update()
