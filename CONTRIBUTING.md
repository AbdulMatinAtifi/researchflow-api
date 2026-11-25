# Contributing

Use Python 3.12. Follow the [setup instructions](README.md#installation-and-startup),
activate your virtual environment, then install development dependencies with
`python -m pip install -r requirements-dev.txt`.

1. Branch from the current `main`. Use a short name such as `docs/api-examples`.
2. Keep commits focused and use a descriptive subject, such as
   `docs: clarify summary calculations`.
3. Follow the repository's Ruff rules and keep HTTP handling, validation, and
   service logic in their existing layers.
4. Run the [local quality checks](docs/ci.md#local-verification), including the
   full test suite and 90% application coverage gate. Use disposable databases
   for new database cases and include regression coverage for behavior changes.
5. Open a pull request targeting `main`. Explain the change, verification
   performed, and any configuration impact. Wait for CI and request review
   when another maintainer is available.

Keep local `.env` files, database files, virtual environments, coverage output,
and credentials out of commits. Use synthetic data in examples and tests.
If you discover a security issue, contact a maintainer privately before
publishing reproducible details.
