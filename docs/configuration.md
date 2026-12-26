# Configuration

Create `.runvariance.toml` in the root of your Python project with `runvariance init`.

```toml
[project]
name = "my-project"

[execution]
runs = 10
timeout = 120
continue_on_error = true
random_order = false
# seed = 42017

[analysis]
minimum_runs = 5

[report]
formats = ["terminal", "html", "json"]
output_dir = "runvariance-reports"

[storage]
enabled = true
database = ".runvariance/history.db"

[pytest]
test_paths = []
```

CLI options override file settings. `--seed` implies randomized ordering. If a base seed is configured, it is used only when randomized ordering is enabled. The base seed is recorded in each session; each execution attempt records the derived per-run seed.

An empty `test_paths` list lets pytest apply its own project-level discovery settings (for example `testpaths` in `pyproject.toml` or `pytest.ini`). Set explicit paths only when you want to override discovery.

Configuration uses strict validation: unknown keys and invalid values are rejected rather than silently ignored.
