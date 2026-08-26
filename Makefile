.PHONY: install audit report competition-snapshot test

install:
	python3 -m pip install -e '.[dev]'

audit:
	python3 -m surgeryai.cli audit --root ..

report:
	python3 scripts/generate_data_audit.py --root .. --output reports

competition-snapshot:
	python3 scripts/snapshot_competition.py

test:
	python3 -m pytest
