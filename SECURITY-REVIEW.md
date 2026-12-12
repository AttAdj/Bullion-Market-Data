# Security review — v1.1 preparation

Reviewed local v1.0 source; 30 existing unit tests passed in Linux. Windows and live release tests remain outstanding.

Existing controls: desktop HTTP server binds to 127.0.0.1; exact Host validation; random form token checked with compare_digest; POST body limited to 8192 bytes; restrictive CSP and no-store on HTML responses.

Findings: private/ is missing from the existing local .gitignore (database patterns alone do not protect reports or repo configuration). Cloud snapshot ingestion lacks strict schema and response-size limits and fetches mutable main paths rather than the observed tree revision. Dashboard errors may disclose local details. Dependency range is not pinned. Local HTTP requests need further origin/content-type and timeout tests. No signed updater, trusted signing key, backup/rollback or release verification exists yet.

Release gates: explicit source-only allowlist; exclude private data and reports; validate bounded public inputs; pin dependencies; test Windows and Linux; establish independent trusted release signing and verification before enabling automatic execution; backup SQLite using its backup API and test rollback. Do not publish private data, credentials or signing keys. Keep the existing production collector unchanged until changes are tested.
