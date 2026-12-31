install:
	uv sync --all-groups

up:
	uv run flet run --web

up-phone:
	uv run flet run --ios

test:
	PYTHONPATH=src uv run python -m unittest discover -s tests
