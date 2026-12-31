"""Persistence: save/load projects as JSON (models only, no UI)."""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any

from .goal import Goal
from .project import Project


class CorruptStorageError(Exception):
    """The projects file is invalid. It was moved to backup_path."""

    def __init__(self, backup_path: Path) -> None:
        super().__init__(f"Invalid projects file, moved to {backup_path}")
        self.backup_path = backup_path


def _goal_to_dict(goal: Goal) -> dict[str, Any]:
    """Serialize a Goal tree to a JSON-serializable dict (no view)."""
    return {
        "name": goal.name,
        "description": goal.description,
        "is_done": goal.is_done,
        "priority": goal.priority,
        "collapsed": goal.collapsed,
        "child_goals": [_goal_to_dict(c) for c in goal.child_goals],
    }


def _goal_from_dict(data: dict[str, Any], parent: Goal | None = None) -> Goal:
    """Deserialize a Goal from dict; parent_goals set to parent."""
    goal = Goal(
        name=data.get("name", ""),
        description=data.get("description", ""),
        is_done=data.get("is_done", False),
        priority=float(data.get("priority", 0)),
        parent_goals=parent,
        collapsed=data.get("collapsed", False),
    )
    for c in data.get("child_goals", []):
        child = _goal_from_dict(c, parent=goal)
        goal.child_goals.append(child)
    return goal


def _project_to_dict(project: Project) -> dict[str, Any]:
    """Serialize a Project to a JSON-serializable dict."""
    return {
        "name": project.name,
        "description": project.description,
        "main_goal": _goal_to_dict(project.main_goal),
    }


def _project_from_dict(data: dict[str, Any]) -> Project:
    """Deserialize a Project from dict."""
    main_goal_data = data.get("main_goal", {})
    main_goal = _goal_from_dict(main_goal_data)
    return Project(
        name=data.get("name", ""),
        description=data.get("description", ""),
        main_goal=main_goal,
    )


def get_storage_path() -> Path:
    """Return the path to the goals JSON file (user config dir)."""
    base = Path.home() / ".config" / "goal-tracker"
    base.mkdir(parents=True, exist_ok=True)
    return base / "projects.json"


def load_projects() -> list[Project]:
    """Load all projects from disk. Returns an empty list if there is no file.

    Raises CorruptStorageError if the content is invalid. The file is set aside
    first, so that the next save does not overwrite it.
    """
    path = get_storage_path()
    if not path.exists():
        return []
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return [_project_from_dict(p) for p in data.get("projects", [])]
    except (ValueError, KeyError, TypeError, AttributeError) as e:
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S-%f")
        backup_path = path.with_name(f"{path.stem}.corrupt-{stamp}.json")
        path.replace(backup_path)
        raise CorruptStorageError(backup_path) from e


def save_projects(projects: list[Project]) -> None:
    """Save all projects to disk. If it fails, the previous file is kept."""
    path = get_storage_path()
    data = {
        "version": 1,
        "projects": [_project_to_dict(p) for p in projects],
    }
    json_str = json.dumps(data, indent=2, ensure_ascii=False)
    # Atomic write: write to temp file then rename
    temp_path = path.with_suffix(".json.tmp")
    try:
        temp_path.write_text(json_str, encoding="utf-8")
        temp_path.replace(path)
    except OSError:
        temp_path.unlink(missing_ok=True)
        raise
