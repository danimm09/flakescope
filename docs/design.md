# Product design principles

RunVariance is designed as a local-first test reliability workbench rather than a hosted test management service.

## User experience

- The CLI is the fast path: clear progress, stable exit semantics, concise tables, and no mandatory dashboard server.
- The HTML report is a portable investigation artifact: responsive, self-contained, keyboard-accessible, searchable, and usable offline.
- The JSON report is the integration surface for scripts and other tools.
- GitHub Actions receives a concise Markdown summary without requiring a token or external service.

## Visual system

- Dark navy surfaces for long technical sessions.
- Teal for RunVariance identity and neutral navigation.
- Green, amber, red, and blue are reserved for test states and evidence categories.
- Dense data is progressively disclosed: summaries first, attempt traces inside expandable details.
- No external fonts, analytics, remote images, chart CDNs, or JavaScript framework are required by the HTML report.

## Product principles

1. Evidence before inference.
2. Local data ownership by default.
3. Reproducible experiments.
4. Minimal required dependencies.
5. Clear distinction between test failures and execution infrastructure errors.
6. No silent source-code edits, automatic quarantine, or remote uploads.
