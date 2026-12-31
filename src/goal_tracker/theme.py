"""Colors and shapes of the app, in light and dark."""

import flet as ft

# One color per branch of the graph, readable on light and dark surfaces
BRANCH_COLORS = (
    "#3B82F6",  # blue
    "#10B981",  # green
    "#F59E0B",  # amber
    "#EC4899",  # pink
    "#8B5CF6",  # violet
    "#06B6D4",  # cyan
)
DEPENDENCY_COLOR = "#EF6C4D"

CARD_RADIUS = 12


def _theme(colors: ft.ColorScheme) -> ft.Theme:
    return ft.Theme(
        color_scheme=colors,
        scaffold_bgcolor=colors.surface,
        dialog_theme=ft.DialogTheme(
            bgcolor=colors.surface_container_lowest,
            shape=ft.RoundedRectangleBorder(radius=16),
            title_text_style=ft.TextStyle(
                size=18, weight=ft.FontWeight.W_600, color=colors.on_surface
            ),
        ),
    )


LIGHT_THEME = _theme(
    ft.ColorScheme(
        primary="#0F766E",
        on_primary="#FFFFFF",
        primary_container="#D5F0EC",
        on_primary_container="#0B4F4A",
        secondary_container="#D5F0EC",
        on_secondary_container="#0B4F4A",
        error="#C2362B",
        on_error="#FFFFFF",
        surface="#F4F6F7",
        surface_container_lowest="#FFFFFF",
        surface_container="#E9EDEF",
        surface_container_high="#E2E7EA",
        on_surface="#17212B",
        on_surface_variant="#5B6875",
        outline="#94A1AD",
        outline_variant="#D8DFE4",
    )
)

DARK_THEME = _theme(
    ft.ColorScheme(
        primary="#2DB8A9",
        on_primary="#04211E",
        primary_container="#12433E",
        on_primary_container="#B5EFE7",
        secondary_container="#12433E",
        on_secondary_container="#B5EFE7",
        error="#F2837A",
        on_error="#3A0D09",
        surface="#11171C",
        surface_container_lowest="#1B232A",
        surface_container="#222C34",
        surface_container_high="#2A353E",
        on_surface="#E6EBEF",
        on_surface_variant="#9AA8B4",
        outline="#667583",
        outline_variant="#303C46",
    )
)
