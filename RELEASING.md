# Releasing

1. Update the version in Python, TypeScript, n8n, and `server.json`.
2. Run Python and TypeScript tests, artifact checks, and benchmarks.
3. Commit and create a tag such as `v1.3.0`.
4. Push the branch and tag.
5. Configure PyPI Trusted Publishing for `.github/workflows/release.yml`, environment `pypi`.
6. Configure npm Trusted Publishing for the same repository/workflow.

The GitHub Action release workflow uses the floating `@release/v1` PyPA action tag, Node 22, and npm provenance. Publishing is intentionally not performed by local agent runs.
