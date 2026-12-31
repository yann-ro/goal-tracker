"""Tests of the dependencies, the progress and the next actions."""

import unittest
from unittest.mock import MagicMock

from goal_tracker import graph, storage
from goal_tracker.goal import DependencyLink, Goal, GoalView
from goal_tracker.project import Project, ProjectView


def add(parent: Goal, name: str) -> Goal:
    goal = Goal(name=name, parent_goals=parent)
    parent.child_goals.append(goal)
    return goal


def view_of(goal: Goal) -> GoalView:
    assert goal.view is not None
    return goal.view


class GraphTestCase(unittest.TestCase):
    """root > a (a1, a2), b (b1), c"""

    def setUp(self) -> None:
        self.root = Goal(name="root")
        self.a, self.b, self.c = (add(self.root, n) for n in "abc")
        self.a1, self.a2 = add(self.a, "a1"), add(self.a, "a2")
        self.b1 = add(self.b, "b1")

    def ready(self) -> list[str]:
        return [g.name for g in graph.next_actions(self.root)]


class CycleTest(GraphTestCase):
    def test_family_and_itself(self) -> None:
        for blocker in (self.a, self.a1, self.root):
            self.assertTrue(graph.would_create_cycle(self.a, blocker))

    def test_unrelated_and_sibling(self) -> None:
        self.assertFalse(graph.would_create_cycle(self.a, self.b))
        self.assertFalse(graph.would_create_cycle(self.a1, self.a2))

    def test_direct_and_transitive(self) -> None:
        self.b.blocked_by = [self.a]
        self.assertTrue(graph.would_create_cycle(self.a, self.b))
        self.c.blocked_by = [self.b]
        self.assertTrue(graph.would_create_cycle(self.a, self.c))
        self.assertFalse(graph.would_create_cycle(self.c, self.a))

    def test_through_the_hierarchy(self) -> None:
        # b waits for a, so b1 does too: a1 cannot wait for b1
        self.b.blocked_by = [self.a]
        self.assertTrue(graph.would_create_cycle(self.a1, self.b1))


class StateTest(GraphTestCase):
    def test_blockers_are_inherited_and_released(self) -> None:
        self.b.blocked_by = [self.a]
        self.assertEqual(graph.open_blockers(self.b1), [self.a])
        self.a.is_done = True
        self.assertEqual(graph.open_blockers(self.b1), [])

    def test_a_blocker_under_a_done_goal_is_released(self) -> None:
        self.c.blocked_by = [self.a1]
        self.a.is_done = True
        self.assertEqual(graph.open_blockers(self.c), [])

    def test_progress(self) -> None:
        self.assertEqual(graph.progress(self.root), 0)
        self.a1.is_done = True
        self.assertEqual(graph.progress(self.a), 0.5)
        self.assertEqual(graph.progress(self.root), 0.25)  # a1 of a1, a2, b1, c
        self.a.is_done = True
        self.assertEqual(graph.progress(self.a), 1)
        self.assertEqual(graph.progress(self.root), 0.5)

    def test_next_actions(self) -> None:
        self.assertEqual(self.ready(), ["a1", "a2", "b1", "c"])
        self.a.blocked_by = [self.c]
        self.assertEqual(self.ready(), ["c", "b1"])  # c releases a: it comes first
        self.b1.priority = 1.0
        self.assertEqual(self.ready(), ["b1", "c"])

    def test_a_goal_is_ready_once_its_subgoals_are_done(self) -> None:
        self.b1.is_done = True
        self.assertIn("b", self.ready())
        self.b.is_done = True
        self.assertNotIn("b", self.ready())

    def test_everything_done(self) -> None:
        self.root.is_done = True
        self.assertEqual(self.ready(), [])
        self.assertEqual(graph.progress(self.root), 1)


class ViewTest(GraphTestCase):
    def setUp(self) -> None:
        super().setUp()
        self.view = ProjectView(
            Project(name="p", main_goal=self.root), MagicMock(width=800, height=600)
        )

    def links(self) -> list[DependencyLink]:
        return [c for c in self.view.canvas.controls if isinstance(c, DependencyLink)]

    def test_blocked_goal_is_locked_then_released(self) -> None:
        self.view.update_goal(self.b, 0, [self.c])
        self.assertEqual(len(self.links()), 1)
        self.assertTrue(view_of(self.b1).checkbox.disabled)
        self.view.set_goal_done(self.c, True)
        self.assertFalse(view_of(self.b1).checkbox.disabled)
        self.assertEqual(view_of(self.root).progress_text.value, "25 %")

    def test_cyclic_blocker_is_ignored(self) -> None:
        self.view.update_goal(self.b, 0, [self.a])
        self.view.update_goal(self.a, 0, [self.b, self.c])
        self.assertEqual(self.a.blocked_by, [self.c])

    def test_deleting_a_blocker_releases_the_goal(self) -> None:
        self.view.update_goal(self.b, 0, [self.a1])
        self.view.delete_goal(view_of(self.a))
        self.assertEqual(self.b.blocked_by, [])
        self.assertEqual(self.links(), [])
        self.assertFalse(view_of(self.b).checkbox.disabled)


class StorageTest(GraphTestCase):
    def reload(self, data: dict) -> dict[str, Goal]:
        root = storage._project_from_dict(data).main_goal
        return {g.name: g for g in graph.iter_goals(root)}

    def test_dependencies_round_trip(self) -> None:
        self.b1.blocked_by = [self.a, self.c]
        goals = self.reload(storage._project_to_dict(Project(main_goal=self.root)))
        self.assertEqual(goals["b1"].blocked_by, [goals["a"], goals["c"]])

    def test_unknown_ids_and_cycles_are_ignored(self) -> None:
        data = storage._project_to_dict(Project(main_goal=self.root))
        a, b, _ = data["main_goal"]["child_goals"]
        a["blocked_by"] = [b["id"], "unknown"]
        b["blocked_by"] = [a["id"]]
        goals = self.reload(data)
        self.assertEqual(goals["a"].blocked_by, [goals["b"]])
        self.assertEqual(goals["b"].blocked_by, [])

    def test_version_1_file(self) -> None:
        child = {"name": "enfant", "child_goals": []}
        goals = self.reload({"main_goal": {"name": "r", "child_goals": [child]}})
        self.assertNotEqual(goals["r"].id, goals["enfant"].id)


if __name__ == "__main__":
    unittest.main()
