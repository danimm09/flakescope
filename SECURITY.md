# Security Policy

FlakeScope executes test code with the current user's permissions; it is an orchestration and analysis tool, **not a sandbox**. JUnit XML, failure messages, stack traces, and generated reports may contain proprietary source details or secrets. Keep reports and the local SQLite database inside trusted storage and avoid uploading them unless your organization's policy permits it.

Subprocesses are started in isolated process groups on POSIX and, where supported, Windows Job Objects. Process cleanup reduces orphaned test processes but does not restrict filesystem, network, credential, or operating-system access by the test code. JUnit import rejects DTD/entity declarations, enforces per-file and file-count limits, and intentionally does not import `system-out`/`system-err` by default.

## Supported versions

| Version | Security support |
|---|---|
| `main` / `0.3.0a10` alpha | Best-effort security fixes during the alpha period; no response-time SLA. |
| Earlier pre-1.0 versions | Not actively maintained; upgrade to the latest source before reporting. |

Because this project is pre-1.0, interfaces and data formats may change between alpha releases. Security fixes will be documented in the changelog.

## Reporting a vulnerability

Please do **not** publish exploitable vulnerabilities in public issues. Once the GitHub repository is available, use **Security → Advisories → Report a vulnerability** if private vulnerability reporting is enabled. The repository maintainer should enable private vulnerability reporting in the repository's Security settings before announcing a public release.

If that feature is not available, contact the maintainer privately through the contact method on the GitHub profile. Include the affected version, impact, reproduction steps, and any relevant logs with secrets removed.
