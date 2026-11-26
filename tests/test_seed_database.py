"""Exercise the seed command with isolated, disposable SQLite files."""

from datetime import date
from pathlib import Path

import pytest
from sqlalchemy import func, inspect, select
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import Settings
from app.database import migrations, session
from app.models import Experiment, ExperimentStatus, Project, ProjectStatus, Task
from app.models.task import TaskPriority, TaskStatus
from scripts import seed_database
from scripts.demo_data import PREFIX, PROJECTS, SYNTHETIC, demo_name

MODELS = (Project, Task, Experiment)


@pytest.fixture
def unmigrated_seed_settings(
    monkeypatch: pytest.MonkeyPatch,
    database_engine: Engine,
    database_session_factory: sessionmaker[Session],
) -> Settings:
    settings = Settings(
        APP_ENV="development",
        environment="development",
        database_url=str(database_engine.url),
        test_database_url=None,
        _env_file=None,
    )
    monkeypatch.setattr(seed_database, "get_settings", lambda: settings)
    monkeypatch.setattr(session, "SessionLocal", database_session_factory)
    return settings


@pytest.fixture
def settings_for_seed(
    unmigrated_seed_settings: Settings, migrated_database: None
) -> Settings:
    return unmigrated_seed_settings


def counts(factory: sessionmaker[Session]) -> tuple[int, ...]:
    with factory() as db:
        return tuple(
            db.execute(select(func.count()).select_from(model)).scalar_one()
            for model in MODELS
        )


def test_seed_relationships_statuses_and_json(
    settings_for_seed: Settings,
    database_session_factory: sessionmaker[Session],
    capsys: pytest.CaptureFixture[str],
) -> None:
    assert seed_database.main([]) == 0
    output = capsys.readouterr().out
    assert "Database target:" in output
    assert "Created: 3 projects, 9 tasks, 6 experiments" in output
    assert counts(database_session_factory) == (3, 9, 6)
    with database_session_factory() as db:
        projects = list(db.scalars(select(Project)))
        assert {p.status for p in projects} == {
            ProjectStatus.PLANNED,
            ProjectStatus.IN_PROGRESS,
            ProjectStatus.COMPLETED,
        }
        tasks = [task for project in projects for task in project.tasks]
        assert {task.status for task in tasks} == set(TaskStatus)
        assert {task.priority for task in tasks} == set(TaskPriority)
        experiments = list(db.scalars(select(Experiment)))
        assert {item.status for item in experiments} == set(ExperimentStatus)
        for data in PROJECTS:
            project = next(p for p in projects if p.title == demo_name(data.title))
            assert len(project.tasks) == 3
            assert sum(len(task.experiments) for task in project.tasks) == 2
            for task_data in data.tasks:
                task = next(
                    t for t in project.tasks if t.title == demo_name(task_data.title)
                )
                assert task.project is project
                if task_data.experiment is None:
                    assert not task.experiments
                    continue
                assert len(task.experiments) == 1
                experiment = task.experiments[0]
                assert experiment.task is task
                assert experiment.name == demo_name(task_data.experiment.name)
                assert experiment.parameters == task_data.experiment.parameters
                assert experiment.metrics == {
                    "illustrative_synthetic_values": task_data.experiment.scores
                }
                assert experiment.notes == SYNTHETIC


def test_idempotency_repairs_missing_records_and_preserves_edits(
    settings_for_seed: Settings,
    database_session_factory: sessionmaker[Session],
    capsys: pytest.CaptureFixture[str],
) -> None:
    assert seed_database.main([]) == 0
    capsys.readouterr()
    with database_session_factory.begin() as db:
        project = db.scalars(select(Project).order_by(Project.id)).first()
        assert project is not None
        task = next(task for task in project.tasks if task.experiments)
        experiment = task.experiments[0]
        project.description = "Edited project"
        task.description = "Edited task"
        experiment.notes = "Edited experiment"
        ids = project.id, task.id, experiment.id
        db.add(Project(title=f"{PREFIX} Personal project", start_date=date(2026, 1, 1)))
    assert seed_database.main([]) == 0
    assert "Skipped: 3 projects, 9 tasks, 6 experiments" in capsys.readouterr().out
    assert counts(database_session_factory) == (4, 9, 6)
    with database_session_factory.begin() as db:
        project, task, experiment = (
            db.get(model, key) for model, key in zip(MODELS, ids, strict=True)
        )
        assert project.description == "Edited project"
        assert task.description == "Edited task"
        assert experiment.notes == "Edited experiment"
        db.delete(experiment)
    assert seed_database.main([]) == 0
    assert "Created: 0 projects, 0 tasks, 1 experiment" in capsys.readouterr().out
    assert counts(database_session_factory) == (4, 9, 6)


def test_dry_run_does_not_change_migrated_database(
    settings_for_seed: Settings,
    capsys: pytest.CaptureFixture[str],
) -> None:
    target = seed_database.validate_target(settings_for_seed)
    before = target.read_bytes()
    assert seed_database.main(["--dry-run"]) == 0
    assert target.read_bytes() == before
    assert "Would create: 3 projects, 9 tasks, 6 experiments" in capsys.readouterr().out
    assert seed_database.main([]) == 0
    capsys.readouterr()
    before = target.read_bytes()
    assert seed_database.main(["--dry-run"]) == 0
    output = capsys.readouterr().out
    assert "Skipped: 3 projects, 9 tasks, 6 experiments" in output
    assert "Would create: 0 projects, 0 tasks, 0 experiments" in output
    assert target.read_bytes() == before


@pytest.mark.parametrize("existing", [True, False])
def test_dry_run_refuses_uninitialized_database(
    unmigrated_seed_settings: Settings,
    capsys: pytest.CaptureFixture[str],
    existing: bool,
) -> None:
    target = seed_database.validate_target(unmigrated_seed_settings)
    if existing:
        target.touch()
    with pytest.raises(SystemExit) as error:
        seed_database.main(["--dry-run"])
    assert error.value.code == 1
    assert "docs/migrations.md" in capsys.readouterr().err
    assert target.exists() == existing
    if existing:
        assert target.read_bytes() == b""


@pytest.mark.parametrize("confirmation", ["incorrect", seed_database.CONFIRMATION])
def test_interactive_confirmation(
    settings_for_seed: Settings,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    confirmation: str,
) -> None:
    target = seed_database.validate_target(settings_for_seed)

    def enter(prompt: str) -> str:
        assert seed_database.CONFIRMATION in prompt
        assert str(target) in capsys.readouterr().out
        return confirmation

    monkeypatch.setattr("builtins.input", enter)
    confirmed = confirmation == seed_database.CONFIRMATION
    assert seed_database.main(["--reset"]) == (0 if confirmed else 1)
    assert target.exists()


def test_yes_without_reset_is_rejected(
    unmigrated_seed_settings: Settings, capsys: pytest.CaptureFixture[str]
) -> None:
    with pytest.raises(SystemExit) as exc:
        seed_database.main(["--yes"])
    assert exc.value.code == 2
    assert "--yes requires --reset" in capsys.readouterr().err
    assert not seed_database.validate_target(unmigrated_seed_settings).exists()


def test_reset_restores_eligible_values_and_preserves_unrelated_descendants(
    settings_for_seed: Settings,
    database_session_factory: sessionmaker[Session],
    capsys: pytest.CaptureFixture[str],
) -> None:
    assert seed_database.main([]) == 0
    capsys.readouterr()
    with database_session_factory.begin() as db:
        projects = list(db.scalars(select(Project).order_by(Project.id)))
        protected, eligible, other_demo = projects
        protected.description = "Keep this project edit"
        task = next(task for task in protected.tasks if task.experiments)
        task.description = "Keep this task edit"
        task.experiments[0].notes = "Reset this experiment edit"
        eligible.description = "Reset this project edit"
        unrelated_project = Project(
            title=f"{PREFIX} Personal project", start_date=date(2026, 1, 1)
        )
        unrelated_task = Task(title=f"{PREFIX} Personal task", project=other_demo)
        unrelated_experiment = Experiment(
            name=f"{PREFIX} Personal experiment",
            research_method="Observation",
            task=task,
        )
        db.add_all([unrelated_project, unrelated_task, unrelated_experiment])
        db.flush()
        protected_ids = protected.id, task.id, other_demo.id
        unrelated_ids = unrelated_project.id, unrelated_task.id, unrelated_experiment.id

    assert seed_database.main(["--reset", "--yes"]) == 0
    output = capsys.readouterr().out
    assert "Deleted: 1 project, 8 tasks, 6 experiments" in output
    assert "Preserved: 2 projects, 1 task, 0 experiments" in output
    assert "contains unrelated experiments" in output
    assert counts(database_session_factory) == (4, 10, 7)
    with database_session_factory() as db:
        protected = db.get(Project, protected_ids[0])
        task = db.get(Task, protected_ids[1])
        assert (
            protected is not None and protected.description == "Keep this project edit"
        )
        assert task is not None and task.description == "Keep this task edit"
        assert {item.notes for item in task.experiments} == {SYNTHETIC, None}
        assert db.get(Project, protected_ids[2]) is not None
        for model, key in zip(MODELS, unrelated_ids, strict=True):
            assert db.get(model, key) is not None
        restored = db.scalar(
            select(Project).where(Project.title == demo_name(PROJECTS[1].title))
        )
        assert restored is not None and restored.description == SYNTHETIC


def test_reset_recreation_failure_rolls_back_deletions(
    settings_for_seed: Settings,
    database_engine: Engine,
    database_session_factory: sessionmaker[Session],
    capsys: pytest.CaptureFixture[str],
) -> None:
    assert seed_database.main([]) == 0
    with database_session_factory.begin() as db:
        project = db.scalars(select(Project).order_by(Project.id)).first()
        assert project is not None
        project.description = "Preserve across failed reset"
        project_id = project.id
    with database_engine.begin() as connection:
        connection.exec_driver_sql(
            "CREATE TRIGGER reject_seed BEFORE INSERT ON experiments "
            "BEGIN SELECT RAISE(ABORT, 'private-driver-message'); END"
        )
    with pytest.raises(SystemExit) as exc:
        seed_database.main(["--reset", "--yes"])
    assert exc.value.code == 1
    error = capsys.readouterr().err
    assert "Changes were rolled back" in error
    assert "private-driver-message" not in error
    assert counts(database_session_factory) == (3, 9, 6)
    with database_session_factory() as db:
        project = db.get(Project, project_id)
        assert (
            project is not None
            and project.description == "Preserve across failed reset"
        )


def test_ambiguous_demo_keys_abort_without_modifying_existing_database(
    settings_for_seed: Settings,
    database_session_factory: sessionmaker[Session],
    capsys: pytest.CaptureFixture[str],
) -> None:
    assert seed_database.main([]) == 0
    with database_session_factory.begin() as db:
        db.add(
            Project(title=demo_name(PROJECTS[-1].title), start_date=date(2026, 1, 1))
        )
    before = seed_database.validate_target(settings_for_seed).read_bytes()
    with pytest.raises(SystemExit) as error:
        seed_database.main(["--reset", "--yes"])
    assert error.value.code == 1
    assert "matches multiple records" in capsys.readouterr().err
    assert seed_database.validate_target(settings_for_seed).read_bytes() == before


@pytest.mark.parametrize(
    ("changes", "message"),
    [
        ({"app_env": None}, "APP_ENV=development"),
        ({"app_env": "test"}, "APP_ENV=development"),
        ({"app_env": "production"}, "APP_ENV=development"),
        ({"app_env": "unknown"}, "APP_ENV=development"),
        ({"environment": "production"}, "development app environment"),
        ({"database_url": "sqlite:///:memory:"}, "file-backed SQLite"),
        ({"database_url": "sqlite://"}, "file-backed SQLite"),
        (
            {"database_url": "sqlite:///file:demo?mode=memory&uri=true"},
            "plain local SQLite",
        ),
        ({"database_url": "postgresql://name:secret@example.com/db"}, "local SQLite"),
    ],
)
def test_unsafe_settings_are_rejected_before_session(
    unmigrated_seed_settings: Settings,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    changes: dict[str, str | None],
    message: str,
) -> None:
    settings = unmigrated_seed_settings.model_copy(update=changes)
    monkeypatch.setattr(seed_database, "get_settings", lambda: settings)
    monkeypatch.setattr(
        seed_database,
        "run_seed",
        lambda *args, **kwargs: pytest.fail("Seed runner invoked"),
    )
    with pytest.raises(SystemExit) as error:
        seed_database.main([])
    assert error.value.code == 1
    output = capsys.readouterr().err
    assert message in output
    assert "secret" not in output
    assert not seed_database.validate_target(unmigrated_seed_settings).exists()


def test_matching_test_database_is_rejected_even_with_relative_path(
    unmigrated_seed_settings: Settings,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.chdir(tmp_path)
    unmigrated_seed_settings.test_database_url = "sqlite:///./researchflow-test.db"
    monkeypatch.setattr(
        seed_database,
        "run_seed",
        lambda *args, **kwargs: pytest.fail("Seed runner invoked"),
    )
    with pytest.raises(SystemExit) as error:
        seed_database.main([])
    assert error.value.code == 1
    assert "configured test database" in capsys.readouterr().err
    assert not (tmp_path / "researchflow-test.db").exists()


def test_explicit_environment_resolves_from_dotenv(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("APP_ENV", raising=False)
    assert Settings().app_env is None
    (tmp_path / ".env").write_text("APP_ENV=development\n", encoding="utf8")
    assert Settings().app_env == "development"
    monkeypatch.setenv("APP_ENV", "production")
    assert Settings().app_env == "production"


def test_seed_target_is_distinct_from_another_isolated_database(
    settings_for_seed: Settings, tmp_path: Path
) -> None:
    other = session.build_engine(f"sqlite:///{tmp_path / 'other.db'}")
    try:
        assert seed_database.main([]) == 0
        assert inspect(other).get_table_names() == []
    finally:
        other.dispose()


@pytest.mark.parametrize("state", ["older", "unknown"])
def test_seed_refuses_incompatible_revision(
    settings_for_seed: Settings,
    database_engine: Engine,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    state: str,
) -> None:
    if state == "older":
        monkeypatch.setattr(migrations, "expected_heads", lambda: frozenset({"next"}))
    else:
        with database_engine.begin() as connection:
            connection.exec_driver_sql(
                "UPDATE alembic_version SET version_num = 'unknown'"
            )
    target = seed_database.validate_target(settings_for_seed)
    before = target.read_bytes()
    for args in ([], ["--dry-run"], ["--reset", "--yes"]):
        with pytest.raises(SystemExit) as error:
            seed_database.main(args)
        assert error.value.code == 1
        assert "must be at migration head" in capsys.readouterr().err
        assert target.read_bytes() == before
