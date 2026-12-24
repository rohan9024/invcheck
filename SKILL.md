---
name: invcheck
description: Deterministic invoice integrity and e-invoice pre-flight guidance for AI-extracted financial documents.
license: MIT
compatibility: Python 3.10+ or Node.js 20+
metadata:
  version: 3.0.0
allowed-tools:
  - invcheck
---

# invcheck agent skill

Use `verify` for read-only financial checks. Use `suggest_patches` for dry-run changes. Apply patches only after an explicit policy decision. Never auto-correct supplier identity, customer identity, bank details, or tax classification. For ambiguous arithmetic candidates, return review feedback rather than guessing.
