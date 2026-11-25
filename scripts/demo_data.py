"""Deterministic synthetic demonstration records."""

from dataclasses import dataclass
from datetime import date

from pydantic import JsonValue

from app.models import ExperimentStatus, ProjectStatus, TaskPriority, TaskStatus

PREFIX = "[RESEARCHFLOW DEMO]"
SYNTHETIC = (
    "Synthetic demonstration data. Metrics are illustrative and are not actual "
    "research results."
)


@dataclass(frozen=True)
class DemoExperiment:
    name: str
    method: str
    status: ExperimentStatus
    parameters: dict[str, JsonValue]
    scores: dict[str, JsonValue]


@dataclass(frozen=True)
class DemoTask:
    title: str
    status: TaskStatus
    priority: TaskPriority
    experiment: DemoExperiment | None = None


@dataclass(frozen=True)
class DemoProject:
    title: str
    status: ProjectStatus
    start_date: date
    tasks: tuple[DemoTask, ...]
    end_date: date | None = None


def demo_name(text: str) -> str:
    return f"{PREFIX} {text}"


PROJECTS = (
    DemoProject(
        "Multimodal Automotive Parts Matching",
        ProjectStatus.IN_PROGRESS,
        date(2026, 1, 12),
        (
            DemoTask(
                "Supplier catalog data extraction",
                TaskStatus.COMPLETED,
                TaskPriority.HIGH,
            ),
            DemoTask(
                "OEM reference normalization",
                TaskStatus.IN_PROGRESS,
                TaskPriority.URGENT,
                DemoExperiment(
                    "Text-based product similarity baseline",
                    "Text similarity benchmark",
                    ExperimentStatus.COMPLETED,
                    {
                        "algorithm": "TF-IDF cosine similarity",
                        "random_seed": 41,
                        "evaluation": {
                            "top_k": [1, 5],
                            "split": "synthetic validation",
                        },
                    },
                    {"precision_at_1": 0.73, "recall_at_5": 0.88},
                ),
            ),
            DemoTask(
                "Multimodal product matching",
                TaskStatus.BLOCKED,
                TaskPriority.HIGH,
                DemoExperiment(
                    "Image similarity evaluation",
                    "Image retrieval benchmark",
                    ExperimentStatus.RUNNING,
                    {
                        "algorithm": "Perceptual hashing",
                        "random_seed": 42,
                        "evaluation": {
                            "image_size": [128, 128],
                            "distance_threshold": 7,
                        },
                    },
                    {"example_hit_rate": 0.64},
                ),
            ),
        ),
    ),
    DemoProject(
        "REST API Reliability Evaluation",
        ProjectStatus.PLANNED,
        date(2026, 2, 9),
        (
            DemoTask(
                "API input validation evaluation",
                TaskStatus.PLANNED,
                TaskPriority.HIGH,
                DemoExperiment(
                    "API validation test experiment",
                    "Boundary-value testing",
                    ExperimentStatus.PLANNED,
                    {
                        "algorithm": "Equivalence partitioning",
                        "random_seed": 43,
                        "evaluation": {"cases": ["missing", "invalid", "boundary"]},
                    },
                    {"example_cases_passed": 18},
                ),
            ),
            DemoTask(
                "Database transaction testing",
                TaskStatus.PLANNED,
                TaskPriority.MEDIUM,
                DemoExperiment(
                    "Database transaction reliability experiment",
                    "Controlled failure injection",
                    ExperimentStatus.FAILED,
                    {
                        "algorithm": "Rollback consistency check",
                        "random_seed": 44,
                        "evaluation": {"isolation": "SQLite", "expected_rows": 0},
                    },
                    {"example_rollback_failures": 1},
                ),
            ),
            DemoTask(
                "Error-handling reliability assessment",
                TaskStatus.PLANNED,
                TaskPriority.LOW,
            ),
        ),
    ),
    DemoProject(
        "Accessible Interface Evaluation",
        ProjectStatus.COMPLETED,
        date(2026, 1, 5),
        (
            DemoTask(
                "Interface accessibility inspection",
                TaskStatus.COMPLETED,
                TaskPriority.HIGH,
                DemoExperiment(
                    "Interface accessibility comparison",
                    "Comparative accessibility inspection",
                    ExperimentStatus.COMPLETED,
                    {
                        "algorithm": "Keyboard navigation checklist",
                        "random_seed": 45,
                        "evaluation": {"variants": ["baseline", "revised"]},
                    },
                    {"example_checks_passed": {"baseline": 7, "revised": 11}},
                ),
            ),
            DemoTask(
                "Automated accessibility evaluation",
                TaskStatus.COMPLETED,
                TaskPriority.MEDIUM,
                DemoExperiment(
                    "Automated accessibility evaluation",
                    "Rule-based accessibility evaluation",
                    ExperimentStatus.COMPLETED,
                    {
                        "algorithm": "Contrast and semantics rules",
                        "random_seed": 46,
                        "evaluation": {"checks": ["contrast", "labels", "landmarks"]},
                    },
                    {"example_rule_violations": 3},
                ),
            ),
            DemoTask(
                "Accessibility issue documentation",
                TaskStatus.COMPLETED,
                TaskPriority.LOW,
            ),
        ),
        end_date=date(2026, 1, 30),
    ),
)
