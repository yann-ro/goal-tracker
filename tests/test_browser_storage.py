"""Tests of the copy of the saved files to the browser."""

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from goal_tracker import browser_storage, storage
from goal_tracker.browser_storage import KEY_PREFIX, BrowserStorage
from goal_tracker.project import Project


class FakePreferences:
    def __init__(self) -> None:
        self.values = {"other-site.projects.json": "not ours"}
        self.writes = 0
        self.accepts = True

    async def get(self, key: str) -> str | None:
        return self.values.get(key)

    async def get_keys(self, key_prefix: str) -> list[str]:
        return [key for key in self.values if key.startswith(key_prefix)]

    async def set(self, key: str, value: str) -> bool:
        self.writes += 1
        if self.accepts:
            self.values[key] = value
        return self.accepts


class BrowserStorageTest(unittest.IsolatedAsyncioTestCase):
    def setUp(self) -> None:
        self.preferences = FakePreferences()
        self.open_page()

    def open_page(self) -> None:
        """Start with an empty folder, as each visit of the website does."""
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "projects.json"
        for module in (storage, browser_storage):
            patcher = patch.object(module, "get_storage_path", return_value=self.path)
            patcher.start()
            self.addCleanup(patcher.stop)
        self.browser = BrowserStorage(self.preferences)

    async def test_files_survive_a_reload(self) -> None:
        storage.save_projects([Project(name="été")])
        storage.save_dark_mode(True)
        await self.browser.persist()
        self.open_page()
        self.assertEqual(storage.load_projects(), [])
        await self.browser.restore()
        self.assertEqual([p.name for p in storage.load_projects()], ["été"])
        self.assertIs(storage.load_dark_mode(), True)

    async def test_other_sites_are_ignored(self) -> None:
        await self.browser.restore()
        self.assertEqual(list(self.path.parent.iterdir()), [])

    async def test_only_changes_are_copied(self) -> None:
        storage.save_projects([Project(name="a")])
        await self.browser.persist()
        await self.browser.persist()
        self.assertEqual(self.preferences.writes, 1)

    async def test_a_corrupt_file_is_kept(self) -> None:
        self.preferences.values[KEY_PREFIX + "projects.json"] = "{broken"
        await self.browser.restore()
        with self.assertRaises(storage.CorruptStorageError):
            storage.load_projects()
        await self.browser.persist()
        backups = [k for k in self.preferences.values if "corrupt" in k]
        self.assertEqual([self.preferences.values[k] for k in backups], ["{broken"])

    async def test_a_refused_copy_is_reported_then_retried(self) -> None:
        storage.save_projects([Project(name="a")])
        self.preferences.accepts = False
        with self.assertRaises(OSError):
            await self.browser.persist()
        self.preferences.accepts = True
        await self.browser.persist()
        self.assertIn(KEY_PREFIX + "projects.json", self.preferences.values)


if __name__ == "__main__":
    unittest.main()
