"""Seed the local development database with synthetic ResearchFlow records."""

import argparse
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

from pydantic import ValidationError
from sqlalchemy import inspect, select
from sqlalchemy.engine import URL, make_url
from sqlalchemy.exc import ArgumentError, MultipleResultsFound, SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.database.base import Base
from app.models import Experiment, Project, Task
from scripts.demo_data import (
    PROJECTS,
    SYNTHETIC,
    DemoExperiment,
    DemoProject,
    DemoTask,
    demo_name,
)

CONFIRMATION = "RESET RESEARCHFLOW DEMO DATA"


class SeedError(Exception):
    """An actionable seed failure safe to display at the command line."""


@dataclass
class SeedReport:
    counts: Counter[tuple[str, str]] = field(default_factory=Counter)
    lines: list[str] = field(default_factory=list)

    def record(self, action: str, kind: str, name: str) -> None:
        self.counts[action, kind] += 1
        self.lines.append(f"{action.capitalize()} {kind}: {name}")

    def print(self, *, dry_run: bool) -> None:
        if dry_run:
            print("Dry run: no changes were made.")
        for line in self.lines:
            print(line)
        for action in (
            "would create" if dry_run else "created",
            "skipped",
            "deleted",
            "preserved",
        ):
            totals = []
            for kind in ("project", "task", "experiment"):
                count = self.counts[action, kind]
                noun = kind if count == 1 else f"{kind}s"
                totals.append(f"{count} {noun}")
            print(f"{action.capitalize()}: {', '.join(totals)}")


def _sqlite_path(url: URL) -> Path:
    name = url.database
    if not name or name == ":memory:":
        raise SeedError("Use a file-backed SQLite database.")
    if (
        url.host is not None
        or url.username is not None
        or url.password is not None
        or url.port is not None
        or url.query
        or name.lower().startswith("file:")
        or name.startswith(("//", "\\\\"))
    ):
        raise SeedError("Use a plain local SQLite file URL without URI options.")
    target = Path(name).resolve()
    if str(target).startswith(("//", "\\\\")):
        raise SeedError("Use a plain local SQLite file URL.")
    if target.exists() and not target.is_file():
        raise SeedError("The SQLite target must be a regular file.")
    return target


def validate_target(settings: Settings) -> Path:
    """Validate the explicit seed environment and return the local file path."""
    if settings.app_env != "development" or settings.environment != "development":
        raise SeedError(
            "Seeding requires APP_ENV=development and a development app environment."
        )
    try:
        url = make_url(settings.database_url)
        if url.drivername not in ("sqlite", "sqlite+pysqlite"):
            raise SeedError("Seeding requires a local SQLite development database.")
        target = _sqlite_path(url)
        if settings.test_database_url:
            test_url = make_url(settings.test_database_url)
            if test_url.get_backend_name() == "sqlite" and test_url.database not in (
                None,
                "",
                ":memory:",
            ):
                test_target = _sqlite_path(test_url)
                if target == test_target or (
                    target.exists()
                    and test_target.exists()
                    and target.samefile(test_target)
                ):
                    raise SeedError("The target is the configured test database.")
    except (ArgumentError, ValueError, OSError) as exc:
        raise SeedError("Could not validate the database URL or file path.") from exc
    return target


def _find_project(db: Session, title: str) -> Project | None:
    return db.scalars(select(Project).where(Project.title == title)).one_or_none()


def _find_task(db: Session, project_id: int, title: str) -> Task | None:
    return db.scalars(
        select(Task).where(Task.project_id == project_id, Task.title == title)
    ).one_or_none()


def _find_experiment(db: Session, task_id: int, name: str) -> Experiment | None:
    return db.scalars(
        select(Experiment).where(Experiment.task_id == task_id, Experiment.name == name)
    ).one_or_none()


def _seed_experiment(
    db: Session | None,
    tables: set[str],
    task: Task | None,
    data: DemoExperiment,
    report: SeedReport,
    *,
    dry_run: bool,
) -> None:
    name = demo_name(data.name)
    experiment = (
        _find_experiment(db, task.id, name)
        if db is not None and task is not None and "experiments" in tables
        else None
    )
    if experiment is not None:
        report.record("skipped", "experiment", name)
        return
    report.record("would create" if dry_run else "created", "experiment", name)
    if db is not None and task is not None and not dry_run:
        db.add(
            Experiment(
                task_id=task.id,
                name=name,
                research_method=data.method,
                status=data.status,
                parameters=data.parameters,
                metrics={"illustrative_synthetic_values": data.scores},
                notes=SYNTHETIC,
            )
        )


def _seed_task(
    db: Session | None,
    tables: set[str],
    project: Project | None,
    data: DemoTask,
    report: SeedReport,
    *,
    dry_run: bool,
) -> None:
    title = demo_name(data.title)
    task = (
        _find_task(db, project.id, title)
        if db is not None and project is not None and "tasks" in tables
        else None
    )
    if task is not None:
        report.record("skipped", "task", title)
    else:
        report.record("would create" if dry_run else "created", "task", title)
        if db is not None and project is not None and not dry_run:
            task = Task(
                project_id=project.id,
                title=title,
                status=data.status,
                priority=data.priority,
                description=SYNTHETIC,
            )
            db.add(task)
            db.flush()
    if data.experiment is not None:
        _seed_experiment(db, tables, task, data.experiment, report, dry_run=dry_run)


def _seed_project(
    db: Session | None,
    tables: set[str],
    data: DemoProject,
    report: SeedReport,
    *,
    dry_run: bool,
) -> None:
    title = demo_name(data.title)
    project = (
        _find_project(db, title) if db is not None and "projects" in tables else None
    )
    if project is not None:
        report.record("skipped", "project", title)
    else:
        report.record("would create" if dry_run else "created", "project", title)
        if db is not None and not dry_run:
            project = Project(
                title=title,
                status=data.status,
                start_date=data.start_date,
                end_date=data.end_date,
                description=SYNTHETIC,
            )
            db.add(project)
            db.flush()
    for task in data.tasks:
        _seed_task(db, tables, project, task, report, dry_run=dry_run)


def reset_demo(db: Session, report: SeedReport) -> None:
    """Remove exact demo records only when their descendants are safe to delete."""
    projects: list[Project] = []
    tasks: list[Task] = []
    for data in PROJECTS:
        project = _find_project(db, demo_name(data.title))
        if project is None:
            continue
        projects.append(project)
        for task_data in data.tasks:
            task = _find_task(db, project.id, demo_name(task_data.title))
            if task is None:
                continue
            tasks.append(task)
            if task_data.experiment is not None:
                experiment = _find_experiment(
                    db, task.id, demo_name(task_data.experiment.name)
                )
                if experiment is not None:
                    db.delete(experiment)
                    report.record("deleted", "experiment", experiment.name)
    db.flush()

    for task in tasks:
        if (
            db.scalar(
                select(Experiment.id).where(Experiment.task_id == task.id).limit(1)
            )
            is not None
        ):
            report.record(
                "preserved", "task", f"{task.title} (contains unrelated experiments)"
            )
        else:
            db.delete(task)
            report.record("deleted", "task", task.title)
    db.flush()

    for project in projects:
        if (
            db.scalar(select(Task.id).where(Task.project_id == project.id).limit(1))
            is not None
        ):
            report.record(
                "preserved", "project", f"{project.title} (contains retained tasks)"
            )
        else:
            db.delete(project)
            report.record("deleted", "project", project.title)
    db.flush()


def run_seed(target: Path, *, dry_run: bool, reset: bool) -> SeedReport:
    """Use the shared session factory, with one transaction for the entire write."""
    report = SeedReport()
    if dry_run and not target.exists():
        for data in PROJECTS:
            _seed_project(None, set(), data, report, dry_run=True)
        return report

    from app.database.session import SessionLocal

    bind = SessionLocal.kw.get("bind")
    if bind is None or _sqlite_path(bind.url) != target:
        raise SeedError("The shared session factory is bound to a different database.")

    if dry_run:
        with SessionLocal() as db:
            tables = set(inspect(db.connection()).get_table_names())
            for data in PROJECTS:
                _seed_project(db, tables, data, report, dry_run=True)
        return report

    with SessionLocal.begin() as db:
        connection = db.connection()
        # Serialize seed writers and include table creation in the same transaction.
        connection.exec_driver_sql("BEGIN IMMEDIATE")
        Base.metadata.create_all(connection)
        if reset:
            reset_demo(db, report)
        tables = set(Base.metadata.tables)
        for data in PROJECTS:
            _seed_project(db, tables, data, report, dry_run=False)
    return report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument(
        "--dry-run", action="store_true", help="Preview changes without writing."
    )
    modes.add_argument(
        "--reset", action="store_true", help="Replace eligible demo records."
    )
    parser.add_argument(
        "--yes", action="store_true", help="Skip the prompt with --reset only."
    )
    args = parser.parse_args(argv)
    if args.yes and not args.reset:
        parser.error("--yes requires --reset")

    try:
        target = validate_target(get_settings())
        print(f"Database target: {target}", flush=True)
        if args.reset:
            print(
                "Reset removes exact predefined demo experiments, tasks and projects. "
                "Parents with unrelated descendants are preserved."
            )
            if (
                not args.yes
                and input(f"Type {CONFIRMATION} to continue: ") != CONFIRMATION
            ):
                print("Reset cancelled. No changes were made.")
                return 1
        report = run_seed(target, dry_run=args.dry_run, reset=args.reset)
    except (EOFError, KeyboardInterrupt):
        print("Seed command interrupted.")
        return 1
    except SeedError as exc:
        parser.exit(1, f"Seed refused: {exc}\n")
    except ValidationError:
        parser.exit(1, "Seed refused: application settings are invalid.\n")
    except MultipleResultsFound:
        parser.exit(1, "Seed failed: a demonstration key matches multiple records.\n")
    except SQLAlchemyError:
        parser.exit(
            1, "Seed failed: database operation failed. Changes were rolled back.\n"
        )
    report.print(dry_run=args.dry_run)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
