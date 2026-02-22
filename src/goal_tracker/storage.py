"""Persistence: save/load projects as JSON (models only, no UI)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .goal import Goal
from .project import Project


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
    """Load all projects from disk. Returns empty list if file missing or invalid."""
    path = get_storage_path()
    if not path.exists():
        return []
    try:
        raw = path.read_text(encoding="utf-8")
        data = json.loads(raw)
        projects_data = data.get("projects", [])
        return [_project_from_dict(p) for p in projects_data]
    except (json.JSONDecodeError, KeyError, TypeError):
        return []


def save_projects(projects: list[Project]) -> None:
    """Save all projects to disk (atomic write to avoid corruption)."""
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
        temp_path.replace(path)  # Atomic on most filesystems
    except Exception:
        # Fallback: direct write if atomic fails
        path.write_text(json_str, encoding="utf-8")
        if temp_path.exists():
            temp_path.unlink()
