# Synthetic JUnit history fixture

This folder contains three synthetic complete suite runs, each split into two JUnit XML shards. The data intentionally includes:

- `tests.auth::test_login`: PASS, FAIL, PASS (an observed outcome inconsistency).
- `tests.auth::test_logout`: PASS in all runs.
- `tests.catalog::test_list_products`: PASS in all runs with a deliberately slower second run (runtime variation).
- `tests.catalog::test_product_detail`: PASS in all runs.

The fixture is synthetic and exists to demonstrate grouped JUnit ingestion. It is not benchmark data and does not represent a real application.

From the repository root, run:

```bash
python -m runvariance import examples/junit-history \
  --group-by-parent --minimum-runs 3 --no-store
```
