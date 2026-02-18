class Goal:
    child_goals: list["Goal"]
    is_done: bool = False
    description: str = ""
    priority: float = 0

    def update_priority(self, new_priority: float) -> None:
        self.priority = new_priority

    def mark_as_done(self) -> None:
        self.is_done = True

    def update_description(self, new_description: str) -> None:
        self.description = new_description


class MainGoal(Goal):
    pass


class SubGoal(Goal):
    parent_goal: Goal
