# Architecture

RunVariance is a local, layered test-observation and analysis tool. It separates collection from interpretation so that the analysis engine does not depend on a particular test framework.

```text
                  ┌──────────────────────────┐
                  │       CLI / config       │
                  └────────────┬─────────────┘
                               │
                 ┌─────────────┴─────────────┐
                 │                           │
        ┌────────▼────────┐        ┌─────────▼────────┐
        │ pytest runner   │        │ JUnit XML import │
        │ child process   │        │ one run / group  │
        └────────┬────────┘        └─────────┬────────┘
                 │                           │
        ┌────────▼────────┐                   │
        │ pytest adapter  │                   │
        └────────┬────────┘                   │
                 └──────────────┬─────────────┘
                                │
                     ┌──────────▼──────────┐
                     │ Framework-neutral  │
                     │ execution attempts │
                     └──────────┬──────────┘
                                │
                     ┌──────────▼──────────┐
                     │ Analysis engine     │
                     │ outcomes + timings  │
                     └──────────┬──────────┘
                                │
               ┌────────────────┼─────────────────┐
               │                │                 │
      ┌────────▼───────┐ ┌──────▼──────┐ ┌────────▼────────┐
      │ SQLite history │ │ HTML / JSON │ │ Console / CI MD │
      └────────────────┘ └─────────────┘ └─────────────────┘
```

## Boundaries

- `core`: framework-independent models, enums, exceptions, and contracts.
- `application`: coordinates analysis sessions and JUnit ingestion.
- `execution`: launches repeated pytest processes, manages timeouts, and captures output.
- `adapters`: translates pytest events or JUnit XML into framework-neutral attempts.
- `analysis`: classifies outcomes and computes reliability/runtime statistics.
- `storage`: preserves local, versioned session history in SQLite.
- `reporting`: presents analysis to terminal, HTML, JSON, and CI consumers.

The analysis engine must not invoke a test runner or read SQLite directly. Framework-specific details remain inside adapters.

## Execution model

The pytest runner launches one child process per repetition. The RunVariance pytest plugin emits JSON Lines events for setup, call, and teardown. The adapter groups those events by pytest node ID and produces one attempt per test per repetition.

Random order is applied through pytest's collection hook and a per-run seed. The seed is stored so developers can replay the same ordering with the same collected test set.

Separate processes reduce in-process state carryover, but they do not isolate files, network services, databases, subprocesses spawned by tests, or other system resources. This is not a security sandbox.

## JUnit XML ingestion

JUnit XML is an interchange format with real-world dialect differences. The importer accepts common `<testsuite>` and `<testsuites>` structures, including XML namespaces. Each XML file is one complete suite run by default. With `--group-by-parent`, all XML files directly discovered under the same parent directory form one run, useful when a runner writes one file per test class or shard.

The importer rejects DTD/entity declarations, enforces an individual report size limit, ignores stdout/stderr by default to avoid importing secrets, and rejects duplicate test identities within a single run. Vendor-specific retry metadata is not interpreted as multiple attempts in this release.

JUnit XML typically provides total test-case duration but not pytest-style setup/call/teardown phases. Imported duration is stored as a `total` measurement and must not be interpreted as a measured phase breakdown. JUnit `<failure>` maps to `FAILED`; `<error>` maps to `ERROR` and is excluded from the PASS/FAIL denominator.

## Analysis model

The same test identity is aggregated over completed suite-run indexes. The analysis reports:

- PASS/FAIL rates and PASS/FAIL transitions.
- Evidence-based status and a Wilson interval for the observed failure proportion.
- Total-duration mean, median, nearest-rank p95, standard deviation, MAD, and coefficient of variation.
- Phase-level timing summaries when phase data exists.
- How many completed suite runs did not contain an observation for that test.

An absent test is not counted as a failure. It is surfaced as an observation gap because the reason may be collection drift, conditional discovery, a partial report, or an interrupted run.

## Persistence and compatibility

SQLite stores sessions, per-test aggregates, and per-attempt evidence. Migrations are forward-only and additive where possible. JSON reports have an explicit schema version. New fields should be optional when adding backwards-compatible report information; breaking changes require a schema version increment.

## Reproducibility

A report should include the source revision where available. Comparisons across different source revisions may reflect code changes rather than flaky behavior. Comparisons also depend on comparable runner, OS, runtime, machine load, and external services; those factors should be recorded by the consuming CI workflow where possible.
