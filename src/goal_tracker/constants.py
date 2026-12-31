"""Shared constants for goal nodes and project layout."""

# Goal node dimensions (used in GoalView and Connection)
GOAL_NODE_WIDTH = 260
GOAL_NODE_HEIGHT = 64
# Round button on the right edge of a node, to add a subgoal
ADD_BUTTON_SIZE = 28

# Canvas layout (ProjectView)
LAYOUT_X_0 = 48
LAYOUT_Y_0 = 48
LAYOUT_STEP_X = 350
LAYOUT_STEP_Y = 88

# Room for the help text of an empty project
HINT_HEIGHT = 80

# Zoom of the graph
MIN_ZOOM = 0.25
MAX_ZOOM = 2.0

# Height of the top bar, to know how much room the graph has
TOP_BAR_HEIGHT = 56

# Side panel (NextActionsPanel)
NEXT_ACTIONS_WIDTH = 320
# Under this window width, the panel takes the place of the graph
NARROW_WIDTH = 760

# Validation
PROJECT_NAME_MAX_LENGTH = 100
GOAL_NAME_MAX_LENGTH = 200
