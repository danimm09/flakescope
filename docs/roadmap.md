# Public roadmap

RunVariance is in alpha (`0.3.0a7`). The roadmap below shows what has shipped
and what is planned. Dates are intentionaly not committed to; progress is
measured by released versions, resolved issues, and external adoption.

## Phase 1 — Solidity ✅ (shipped)

- Process-tree cleanup on timeout (no orphaned pytest or external-runner processes)
- pytest-xdist support: per-worker JSONL event files combined by the parent
- Consistent grouped test strategy in CI and publish workflows
- Process management unit tests

## Phase 2 — Validation ✅ (shipped)

- Public benchmark corpus with versioned ground-truth labels
  (`benchmark/ground_truth.json`, `benchmark/run_benchmark.py`)
- JUnit XML compatibility fixtures from real runners: pytest, jest-junit,
  Maven Surefire, Gradle, gotestsum, cargo-nextest, dotnet test
- JUnit compatibility unit tests
- Machine-readable benchmark results keyed by corpus revision, environment,
  and command

## Phase 3 — Adoption ✅ (shipped)

- Official GitHub Action: `.github/actions/flakescope-action`
- PyPI-ready installation: `pip install runvariance`, `pipx`, `uv tool`
- Public demo report (`examples/demo-report.html`)
- GitHub Actions integration docs updated with the official action
- Version `0.3.0a7` with publishing checklist

## Phase 4 — Differentiation ✅ (shipped)

- Reliability Fingerprints: deterministic clustering of tests sharing failure
  signatures (`src/runvariance/analysis/fingerprints.py`,
  `runvariance fingerprints`)
- Runtime Regression Intelligence: cross-session duration regression detection
  with environment-equivalence reporting
  (`src/runvariance/analysis/regressions.py`,
  `runvariance regressions SESSION_A SESSION_B`)
- HTML report section for fingerprints
- Unit tests for fingerprints and regressions

## Phase 5 — Ecosystem (in progress)

- Engineering documentation for companies (problem, architecture, decisions,
  validation, security, results): `docs/engineering.md`
- Public roadmap: this document
- Contributor guide and issue/PR templates
- External user onboarding and first 5–10 real-world validations
- Public launch (Show HN, r/Python, r/softwaretesting)

## Future (not scheduled)

- Native adapters beyond pytest, based on user demand
- Stable 1.0 API after real-world validation
- Reliability Fingerprint expansion (cross-session fingerprint correlation)
- Runtime regression confidence intervals and automated bisect guidance

## How to track progress

- Releases are tagged `v*` and published to PyPI via GitHub Actions Trusted
  Publishing.
- The changelog (`CHANGELOG.md`) lists every change by version.
- Issues and pull requests use templates under `.github/`.
- Benchmark results live in `benchmark/results/` and are keyed by corpus
  revision so accuracy claims can be independently reproduced.
