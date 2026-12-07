# Continuous integration and quality assurance

The [CI workflow](../.github/workflows/ci.yml) checks pushes to `main`, pull
requests targeting `main`, and manual runs from **Actions → CI → Run workflow**.
It uses fresh Windows and Ubuntu runners and Python 3.12. Each matrix job installs development
dependencies once into a virtual environment on its dedicated runner. The pip cache uses both
requirements files as inputs. Runs for the same branch or pull request cancel
superseded runs. The job has a 15-minute timeout.

```mermaid
flowchart LR
    Event["Main push, PR to main, or manual run"] --> Matrix["Python 3.12 matrix"]
    Matrix --> Windows["Windows"]
    Matrix --> Ubuntu["Ubuntu"]
    Windows --> Checks["Install and check dependencies, Ruff, compile, pytest"]
    Ubuntu --> Checks
    Checks --> Coverage["Enforce 90% app coverage and upload XML when produced"]
    Ubuntu --> Audit["Strict installed-dependency audit"]
```

## Local verification

Run these commands from the repository root in an activated Python 3.12 virtual
environment. The commands work in Windows PowerShell and Linux shells.

```text
python -m pip install -r requirements-dev.txt
python -m pip check
ruff check .
ruff format --check .
python -m compileall -q app scripts migrations tests
python -m pytest --cov=app --cov-report=term-missing --cov-report=xml --cov-fail-under=90
python -m pip_audit --strict --progress-spinner off
```

To match CI's environment, set the following variables before testing.

| Variable | Value |
| --- | --- |
| `APP_ENV` | `test` |
| `RESEARCHFLOW_ENVIRONMENT` | `test` |
| `RESEARCHFLOW_DATABASE_URL` | `sqlite:///:memory:` |
| `RESEARCHFLOW_TEST_DATABASE_URL` | `sqlite:///:memory:` |

Use `$env:VARIABLE='value'` in PowerShell or `export VARIABLE='value'` in a
Linux shell. Database fixtures create isolated temporary SQLite files where
needed, including in seed tests. The configured application URL cannot point
CI at a development database. On both operating systems, the tests exercise
Alembic upgrades, schema equivalence, verified adoption and backup restore,
readiness, and seeding against migrated disposable databases.

## Coverage and dependency checks

Pytest uses the existing branch coverage settings for `app`. CI fails below
90% and lists uncovered lines in the terminal output. GitHub retains the
`coverage-xml-<runner>` artifacts for seven days when the test step produces the XML
report. The generated file is ignored by Git.

`pip check` validates the installed dependency graph for version conflicts.
`pip-audit` checks the actual installed runtime and development packages,
including transitive dependencies, against the Python Packaging Advisory
Database. The Ubuntu job runs the audit. A known vulnerability or an incomplete scan fails the audit.
Review the affected version, advisory ID, and proposed fix before changing a
pin. Run the complete suite after a change. The workflow publishes no packages
and uses no repository secrets.

[Dependabot](../.github/dependabot.yml) checks pip requirements and GitHub
Actions weekly. It groups development-tool version updates and Action version
updates, limits open update pull requests, and leaves merging to maintainers.
All workflow actions are pinned to release commit SHAs. The workflow uses
read-only repository permissions and checkout does not persist its credentials.

## Investigating failed runs

Open the workflow run and select **Quality checks (Python 3.12, windows-latest)** and **Quality checks (Python 3.12, ubuntu-latest)**. Expand the
first failed step. For test failures, use the traceback and coverage report.
For advisory failures, review the package and advisory ID from the audit.
Network failures can leave the audit incomplete, so rerun after service
recovery. If a newer commit cancels the run, inspect the newer run.

## Recommended branch protection

When repository settings support enforcement, require pull requests into
`main`, require **Quality checks (Python 3.12, windows-latest)** and **Quality checks (Python 3.12, ubuntu-latest)** to pass, and require an
approval when another maintainer is available to review. Block force pushes
and deletion of `main`. The workflow does not create or modify repository
rulesets or branch protection.
