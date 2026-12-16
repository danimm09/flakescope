# Security and privacy

RunVariance is local-first. It does not require an account, telemetry endpoint, hosted dashboard, or remote service to analyze tests.

## Important execution warning

RunVariance runs the target project's test code with the current user's permissions. A child process is not a security sandbox. Tests can read and modify files, inspect environment variables, access the network, start child processes, call external APIs, or mutate shared test services.

Do not run unknown test suites on a machine or account that has credentials or access you would not grant to that code. Prefer disposable containers or virtual machines when analyzing untrusted projects. Those isolation environments must be configured by the user; RunVariance does not create or manage them.

## Captured information

RunVariance captures test IDs, phase outcomes, durations, exception text, stack traces, and a limited tail of pytest output for execution diagnostics. This content can accidentally contain tokens, personal data, URLs, database records, or other secrets printed by tests. Reports and local SQLite history should be treated as potentially sensitive.

Before sharing reports or uploading them as CI artifacts:

- Review stack traces and captured output.
- Do not attach reports from private or untrusted projects to public issues.
- Apply your CI artifact retention and access controls.
- Avoid writing secrets to test output in the first place.

## HTML reports

RunVariance also removes common parent-process coverage instrumentation variables before launching the target test process, so measuring RunVariance itself does not silently instrument target tests or distort their timings.

The generated report is static and self-contained. Dynamic text is escaped by the template engine. The report does not load external scripts, fonts, analytics, or other remote resources. This protects the generated page from common HTML injection paths, but does not make the captured test data safe to disclose.

## Disclosure

Report suspected vulnerabilities privately through the repository's security contact or GitHub's private vulnerability reporting feature if enabled.
