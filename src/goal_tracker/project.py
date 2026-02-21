from .goal import Goal, GoalView
import flet as ft
from dataclasses import dataclass


@dataclass
class Project:
    name: str = ""
    description: str = ""
    main_goal = Goal(name="main_goal")


class ProjectView:
    X_0 = 100
    Y_0 = 100
    STEP_X = 300
    STEP_Y = 100

    def __init__(self, name: str, page: ft.Page):
        self.page = page
        self.name = name
        self.canvas = ft.Stack(expand=True)
        self.project = Project(name=name)
        self.init_page()

    def init_page(self) -> None:
        # self.page.scroll = ft.ScrollMode.AUTO
        self.page.add(
            ft.Column(
                [ft.Text(self.name, size=32, weight="bold"), self.canvas],
                alignment=ft.MainAxisAlignment.CENTER,
                horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                expand=True,
            )
        )
        self.add_goal(goal=self.project.main_goal, x=self.X_0, y=self.Y_0)

    def delete_goal(self, goal_view):
        self.canvas.controls.remove(goal_view)
        self.canvas.update()

    def add_goal(self, goal, x, y):
        _view = GoalView(
            goal=goal,
            x=x,
            y=y,
            on_delete=self.delete_goal,
            on_add_subgoal=self.add_subgoal,
        )
        goal.view = _view
        self.canvas.controls.append(_view)
        self.canvas.update()

    def add_subgoal(self, goal):
        x = goal.view.left
        y = goal.view.top
        n = len(goal.child_goals)

        _goal = Goal(name=f"{goal.name}.{n}", parent_goals=goal)

        goal.child_goals.append(_goal)
        self.add_goal(_goal, x=x + n * self.STEP_X, y=y + self.STEP_Y)
