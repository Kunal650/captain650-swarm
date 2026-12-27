# Contributing

- Keep the core dependency-free unless a proposal explains why not.
- Every behaviour change needs a test.
- Every orchestration decision must be ledger-visible.
- Never commit secrets or private data. The ledger is public by design.
- Run: `PYTHONPATH=src python3 -m unittest discover -s tests -v`
