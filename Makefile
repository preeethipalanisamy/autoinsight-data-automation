.PHONY: install run test seed pipeline profile-olist export-analytics

install:
	python -m pip install -e ".[test]"

run:
	python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload

test:
	@set -e; for test_file in tests/test_*.py; do \
		echo "Running $$test_file"; \
		python -m pytest -q "$$test_file"; \
	done

seed:
	python scripts/seed_demo_transactions.py --count 250 --seed 20261202

pipeline:
	python scripts/run_pipeline.py

profile-olist:
	python scripts/profile_olist_dataset.py

export-analytics:
	python scripts/export_analytics.py
