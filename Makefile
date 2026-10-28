VENV    := .venv
PYTHON  := $(shell [ -x $(VENV)/bin/python ] && echo $(VENV)/bin/python || echo python3)
MAIN    := src/main.py
MAP     ?= src/maps/easy/01_linear_path.txt
ARGS    ?=

MYPY_FLAGS := --warn-return-any --warn-unused-ignores --ignore-missing-imports \
              --disallow-untyped-defs --check-untyped-defs

.PHONY: install run cli debug clean lint lint-strict

install:
	python3 -m venv $(VENV)
	$(VENV)/bin/pip install --upgrade pip
	$(VENV)/bin/pip install -r requirements.txt

# opens the pygame window with the map menu
run:
	$(PYTHON) $(MAIN) $(ARGS)

# terminal output only: make cli MAP=src/maps/hard/02_capacity_hell.txt
cli:
	$(PYTHON) $(MAIN) $(MAP) $(ARGS)

debug:
	$(PYTHON) -m pdb $(MAIN) $(MAP) $(ARGS)

clean:
	find . -type d \( -name "__pycache__" -o -name ".mypy_cache" \
		-o -name ".pytest_cache" \) -not -path "./$(VENV)/*" -prune \
		-exec rm -rf {} +
	find . -type f -name "*.pyc" -not -path "./$(VENV)/*" -delete

lint:
	$(PYTHON) -m flake8 .
	$(PYTHON) -m mypy . $(MYPY_FLAGS) --exclude '$(VENV)'

lint-strict:
	$(PYTHON) -m flake8 .
	$(PYTHON) -m mypy . --strict --exclude '$(VENV)'