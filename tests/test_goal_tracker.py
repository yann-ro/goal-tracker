"""Tests of the model, the graph and the storage, without opening a window."""

import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

from goal_tracker import storage
from goal_tracker.goal import Connection, Goal, GoalView
from goal_tracker.project import Project, ProjectView
from goal_tracker.projecthub import ProjectHub


def fake_page() -> MagicMock:
    return MagicMock(width=800, height=600)


def view_of(goal: Goal) -> GoalView:
    assert goal.view is not None
    return goal.view


class StorageTestCase(unittest.TestCase):
    """Redirects the storage to a temporary folder: never touches real data."""

    def setUp(self) -> None:
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "projects.json"
        patcher = patch.object(storage, "get_storage_path", return_value=self.path)
        patcher.start()
        self.addCleanup(patcher.stop)


class ProjectViewTest(unittest.TestCase):
    def setUp(self) -> None:
        self.page = fake_page()
        self.view = ProjectView(Project(name="p"), self.page)
        self.root = self.view.project.main_goal

    def names(self) -> list[str]:
        return [g.name for g in self.root.child_goals]

    def count_nodes(self) -> int:
        return sum(isinstance(c, GoalView) for c in self.view.canvas.controls)

    def test_new_subgoal_name_is_unique_after_a_deletion(self) -> None:
        for _ in range(3):
            self.view.add_subgoal(self.root)
        self.view.delete_goal(view_of(self.root.child_goals[0]))
        self.view.add_subgoal(self.root)
        self.assertEqual(len(set(self.names())), 3)

    def test_main_goal_cannot_be_deleted(self) -> None:
        self.view.add_subgoal(self.root)
        self.view.delete_goal(view_of(self.root))
        self.assertEqual(self.count_nodes(), 2)

    def test_delete_removes_the_subtree_and_its_links(self) -> None:
        self.view.add_subgoal(self.root)
        self.view.add_subgoal(self.root)
        first, second = self.root.child_goals
        self.view.add_subgoal(first)
        self.view.add_subgoal(first.child_goals[0])
        self.view.delete_goal(view_of(first))
        self.assertEqual(self.root.child_goals, [second])
        self.assertEqual(len(self.view.connections), 1)
        self.assertIs(self.view.connections[0].end_view, second.view)
        links = [c for c in self.view.canvas.controls if isinstance(c, Connection)]
        self.assertEqual(len(links), 1)
        self.assertEqual(self.count_nodes(), 2)

    def test_confirmation_only_when_there_are_subgoals(self) -> None:
        self.view.add_subgoal(self.root)
        goal = self.root.child_goals[0]
        self.view.add_subgoal(goal)
        self.view.request_delete_goal(view_of(goal))
        self.page.show_dialog.assert_called_once()
        self.assertEqual(self.root.child_goals, [goal])
        self.view.request_delete_goal(view_of(goal.child_goals[0]))
        self.page.show_dialog.assert_called_once()
        self.assertEqual(goal.child_goals, [])

    def test_fit_scale_shows_the_whole_graph(self) -> None:
        self.assertEqual(self.view.fit_scale(), 1)
        for _ in range(12):
            self.view.add_subgoal(self.root)
        scale = self.view.fit_scale()
        self.assertLess(scale, 1)
        self.assertLessEqual(self.view.max_reach_y * scale, self.page.height)

    def test_nodes_do_not_overlap(self) -> None:
        for _ in range(3):
            self.view.add_subgoal(self.root)
        for goal in list(self.root.child_goals):
            self.view.add_subgoal(goal)
            self.view.add_subgoal(goal)
        nodes = [g for c in self.root.child_goals for g in [c, *c.child_goals]]
        positions = {(view_of(g).left, view_of(g).top) for g in nodes}
        self.assertEqual(len(positions), len(nodes))
        self.assertGreater(self.view.canvas.width, max(x for x, _ in positions))
        self.assertGreater(self.view.canvas.height, max(y for _, y in positions))


class SettingsTest(StorageTestCase):
    def test_dark_mode(self) -> None:
        self.assertIsNone(storage.load_dark_mode())
        storage.save_dark_mode(True)
        self.assertIs(storage.load_dark_mode(), True)
        self.path.with_name("settings.json").write_text("{broken")
        self.assertIsNone(storage.load_dark_mode())


class StorageTest(StorageTestCase):
    def test_round_trip(self) -> None:
        root = Goal(name="racine")
        root.child_goals.append(
            Goal(name="été", is_done=True, priority=2.0, parent_goals=root)
        )
        storage.save_projects([Project(name="p", main_goal=root)])
        (project,) = storage.load_projects()
        (child,) = project.main_goal.child_goals
        self.assertEqual((child.name, child.is_done, child.priority), ("été", True, 2))
        self.assertIs(child.parent_goals, project.main_goal)

    def test_invalid_file_is_set_aside(self) -> None:
        for content in ("{broken", "[]", '{"projects": [3]}'):
            with self.subTest(content):
                self.path.write_text(content)
                with self.assertRaises(storage.CorruptStorageError) as caught:
                    storage.load_projects()
                self.assertEqual(caught.exception.backup_path.read_text(), content)

    def test_failed_save_keeps_the_previous_file(self) -> None:
        storage.save_projects([Project(name="avant")])
        with (
            patch.object(Path, "replace", side_effect=OSError),
            self.assertRaises(OSError),
        ):
            storage.save_projects([Project(name="après")])
        self.assertEqual(storage.load_projects()[0].name, "avant")


class ProjectHubTest(StorageTestCase):
    def setUp(self) -> None:
        super().setUp()
        storage.save_projects([Project(name=n) for n in ("A", "B", "C")])
        self.page = fake_page()
        self.hub = ProjectHub(self.page)

    def names(self) -> list[str]:
        return [item.project.name for item in self.hub._items]

    def test_rename_targets_the_right_project_after_a_close(self) -> None:
        self.hub.close_project(0)
        self.hub._items[0].label._on_save("B2")
        self.assertEqual(self.names(), ["B2", "C"])
        self.assertEqual([p.name for p in storage.load_projects()], ["B2", "C"])

    def test_closing_an_earlier_tab_keeps_the_active_project(self) -> None:
        self.hub.set_active(1)
        self.hub.close_project(0)
        self.assertEqual(self.names()[self.hub.active_index], "B")

    def test_closing_the_last_active_tab_selects_the_previous_one(self) -> None:
        self.hub.set_active(2)
        self.hub.close_project(2)
        self.assertEqual(self.names()[self.hub.active_index], "B")

    def test_panel_replaces_the_graph_on_a_phone(self) -> None:
        self.hub.toggle_next_actions()
        self.assertTrue(self.hub.content_container.visible)
        self.page.width = 375
        self.hub.refresh_ui()
        self.assertFalse(self.hub.content_container.visible)
        self.hub.toggle_next_actions()
        self.assertTrue(self.hub.content_container.visible)

    def test_close_asks_first(self) -> None:
        self.hub.request_close_project(0)
        self.page.show_dialog.assert_called_once()
        self.assertEqual(self.names(), ["A", "B", "C"])

    def test_invalid_file_is_reported_and_kept(self) -> None:
        self.path.write_text("{broken")
        page = fake_page()
        ProjectHub(page)
        page.show_dialog.assert_called_once()
        backups = list(self.path.parent.glob("projects.corrupt-*.json"))
        self.assertEqual([b.read_text() for b in backups], ["{broken"])


if __name__ == "__main__":
    unittest.main()
