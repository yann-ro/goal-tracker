from .goal import Goal, MainGoal, SubGoal


class Project:
    name: str = ""
    description: str = ""
    main_goal: Goal = MainGoal()
    subgoals: list[SubGoal] | None = None
