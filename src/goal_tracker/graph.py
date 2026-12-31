"""Rules of the goal graph: dependencies, progress and next actions.

A goal needs its subgoals and the goals it is blocked by. A goal's blockers
also block everything below it.
"""

from __future__ import annotations

from collections.abc import Iterator

from .goal import Goal


def iter_goals(goal: Goal) -> Iterator[Goal]:
    """Yield a goal, then all its descendants, in display order."""
    yield goal
    for child in goal.child_goals:
        yield from iter_goals(child)


def iter_ancestors(goal: Goal) -> Iterator[Goal]:
    """Yield the parent of a goal, then its grandparent, up to the root."""
    parent = goal.parent_goals
    while parent is not None:
        yield parent
        parent = parent.parent_goals


def goal_path(goal: Goal) -> str:
    """Return the names from the first level down to the goal, without the root."""
    names = [goal.name]
    names += [a.name for a in iter_ancestors(goal) if a.parent_goals is not None]
    return " › ".join(reversed(names))


def is_achieved(goal: Goal) -> bool:
    """A goal is achieved if it is done, or if a goal above it is done."""
    return goal.is_done or any(a.is_done for a in iter_ancestors(goal))


def _all_blockers(goal: Goal) -> list[Goal]:
    """Return the blockers of a goal and those of its ancestors, without duplicates."""
    blockers = list(goal.blocked_by)
    for ancestor in iter_ancestors(goal):
        blockers += ancestor.blocked_by
    return list(dict.fromkeys(blockers))


def open_blockers(goal: Goal) -> list[Goal]:
    """Return the goals that must still be achieved before this one can start."""
    return [b for b in _all_blockers(goal) if not is_achieved(b)]


def would_create_cycle(goal: Goal, blocker: Goal) -> bool:
    """Tell if `goal` blocked by `blocker` would make them wait for each other."""
    waiting = set(iter_goals(goal))
    seen: set[Goal] = set()
    to_visit = [blocker]
    while to_visit:
        current = to_visit.pop()
        if current in waiting:
            return True
        if current not in seen:
            seen.add(current)
            to_visit += current.child_goals
            to_visit += _all_blockers(current)
    return False


def progress(goal: Goal) -> float:
    """Return the share (0 to 1) of achieved goals among the last-level goals."""
    achieved, total = _count_leaves(goal, is_achieved(goal))
    return achieved / total


def _count_leaves(goal: Goal, achieved: bool) -> tuple[int, int]:
    achieved = achieved or goal.is_done
    if not goal.child_goals:
        return int(achieved), 1
    counts = [_count_leaves(child, achieved) for child in goal.child_goals]
    return sum(a for a, _ in counts), sum(t for _, t in counts)


def next_actions(root: Goal) -> list[Goal]:
    """Return the goals that can be worked on now, most useful first.

    Order: priority, then how many goals wait for it, then display order.
    """
    goals = list(iter_goals(root))
    ready = [
        g
        for g in goals
        if not is_achieved(g)
        and all(child.is_done for child in g.child_goals)
        and not open_blockers(g)
    ]
    waiting = dict.fromkeys(ready, 0)
    for goal in goals:
        if not is_achieved(goal):
            for blocker in goal.blocked_by:
                if blocker in waiting:
                    waiting[blocker] += 1
    return sorted(ready, key=lambda g: (-g.priority, -waiting[g]))


def remove_from_dependencies(root: Goal, removed: Goal) -> None:
    """Forget a deleted goal and its descendants in the blockers of all goals."""
    gone = set(iter_goals(removed))
    for goal in iter_goals(root):
        goal.blocked_by = [b for b in goal.blocked_by if b not in gone]
