"""Keeps the saved files when the whole app runs in the browser (website).

There, Python writes to files that disappear with the page. They are copied to
the browser's storage, and written back at startup.
"""

from __future__ import annotations

from typing import Protocol

from .storage import get_storage_path

# The storage is shared by all the sites on the same github.io domain
KEY_PREFIX = "goal-tracker."


class Preferences(Protocol):
    """The part of ft.SharedPreferences used here."""

    async def get(self, key: str) -> str | None: ...
    async def get_keys(self, key_prefix: str) -> list[str]: ...
    async def set(self, key: str, value: str) -> bool: ...


class BrowserStorage:
    """Copies the files of the storage folder to and from the browser."""

    def __init__(self, preferences: Preferences) -> None:
        self._preferences = preferences
        self._copied: dict[str, str] = {}

    async def restore(self) -> None:
        """Write back the files of the last visit. Call it before loading them."""
        folder = get_storage_path().parent
        for key in await self._preferences.get_keys(KEY_PREFIX):
            name = key.removeprefix(KEY_PREFIX)
            text = await self._preferences.get(key)
            if text is not None:
                (folder / name).write_text(text, encoding="utf-8")
                self._copied[name] = text

    async def persist(self) -> None:
        """Copy the files that changed, including any set aside as corrupt."""
        for path in get_storage_path().parent.glob("*.json"):
            text = path.read_text(encoding="utf-8")
            if self._copied.get(path.name) == text:
                continue
            # Before the wait, so that a newer copy started meanwhile wins
            self._copied[path.name] = text
            try:
                saved = await self._preferences.set(KEY_PREFIX + path.name, text)
            except Exception:
                self._copied.pop(path.name, None)
                raise
            if not saved:
                self._copied.pop(path.name, None)
                raise OSError("the browser refused to store the data")
