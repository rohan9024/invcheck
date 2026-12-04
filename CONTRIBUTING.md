# Contributing

Run both runtimes before opening a PR:

```bash
cd python && python -m pytest -q
cd ../typescript && npm ci && npm test
```

Financial changes require a shared fixture, a deterministic expected result, and an explanation of the rounding policy. Do not add runtime dependencies to either core package. Do not claim official compliance certification unless the external validator has actually been run.
