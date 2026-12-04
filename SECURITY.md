# Security

`invcheck` is a local verification library. It does not upload invoice contents. Do not log raw invoice payloads in applications.

Security controls in 1.3.0:

- Python XML rejects `DOCTYPE` and `ENTITY` declarations.
- TypeScript XML pre-flight rejects `DOCTYPE` and `ENTITY` declarations.
- XML payloads are limited to 5 MB and nesting to 64 levels.
- MCP lines are limited to 1 MB.
- Repair patches include `test` guards and stale patches are rejected.
- Verification does not mutate input objects.
- Identifier checks distinguish offline format/checksum results from registry status.

Report vulnerabilities privately through the repository security contact. Never include live invoice data, credentials, or API tokens in an issue.
