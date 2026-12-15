# Atajos para Linux/Mac (en Windows usa directamente los comandos de python)
PY ?= .venv/bin/python

.PHONY: setup demo real test notebooks
setup:
	python -m venv .venv && $(PY) -m pip install -r requirements.txt
demo:
	$(PY) run_all.py
real:
	$(PY) run_all.py --mode real
test:
	$(PY) -m pytest -q
notebooks:
	$(PY) scripts/build_notebooks.py --execute
