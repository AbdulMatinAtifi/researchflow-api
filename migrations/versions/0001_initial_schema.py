"""Initial ResearchFlow database schema."""

import sqlalchemy as sa
from alembic import op

revision = "0001_initial_schema"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    # The ORM's UTCDateTime stores DATETIME in SQLite.
    op.create_table(
        "projects",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("title", sa.String(200), nullable=False),
        sa.Column("description", sa.Text()),
        sa.Column("status", sa.String(11), nullable=False, server_default="planned"),
        sa.Column("start_date", sa.Date(), nullable=False),
        sa.Column("end_date", sa.Date()),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.CheckConstraint(
            "end_date IS NULL OR end_date >= start_date", name="ck_projects_date_range"
        ),
        sa.CheckConstraint(
            "length(trim(title)) > 0 AND length(title) <= 200", name="ck_projects_title"
        ),
        sa.CheckConstraint(
            "length(description) <= 5000", name="ck_projects_description"
        ),
        sa.CheckConstraint(
            "status IN ('planned', 'in_progress', 'completed', 'archived')",
            name="ck_projects_status",
        ),
    )
    op.create_index("ix_projects_status_id", "projects", ["status", "id"])
    op.create_table(
        "tasks",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("project_id", sa.Integer(), nullable=False),
        sa.Column("title", sa.String(200), nullable=False),
        sa.Column("description", sa.Text()),
        sa.Column("status", sa.String(11), nullable=False, server_default="planned"),
        sa.Column("priority", sa.String(6), nullable=False, server_default="medium"),
        sa.Column("due_date", sa.Date()),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.CheckConstraint(
            "length(trim(title)) > 0 AND length(title) <= 200", name="ck_tasks_title"
        ),
        sa.CheckConstraint("length(description) <= 5000", name="ck_tasks_description"),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="CASCADE"),
        sa.CheckConstraint(
            "status IN ('planned', 'in_progress', 'completed', 'blocked')",
            name="ck_tasks_status",
        ),
        sa.CheckConstraint(
            "priority IN ('low', 'medium', 'high', 'urgent')", name="ck_tasks_priority"
        ),
    )
    op.create_index("ix_tasks_project_id_id", "tasks", ["project_id", "id"])
    op.create_index(
        "ix_tasks_project_id_status_id", "tasks", ["project_id", "status", "id"]
    )
    op.create_index(
        "ix_tasks_project_id_priority_id", "tasks", ["project_id", "priority", "id"]
    )
    op.create_table(
        "experiments",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("task_id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(200), nullable=False),
        sa.Column("research_method", sa.String(150), nullable=False),
        sa.Column("status", sa.String(9), nullable=False, server_default="planned"),
        sa.Column(
            "parameters", sa.JSON(), nullable=False, server_default=sa.text("'{}'")
        ),
        sa.Column("metrics", sa.JSON(), nullable=False, server_default=sa.text("'{}'")),
        sa.Column("notes", sa.Text()),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.CheckConstraint(
            "length(trim(name)) > 0 AND length(name) <= 200", name="ck_experiments_name"
        ),
        sa.CheckConstraint(
            "length(trim(research_method)) > 0 AND length(research_method) <= 150",
            name="ck_experiments_research_method",
        ),
        sa.CheckConstraint("length(notes) <= 5000", name="ck_experiments_notes"),
        sa.ForeignKeyConstraint(["task_id"], ["tasks.id"], ondelete="CASCADE"),
        sa.CheckConstraint(
            "status IN ('planned', 'running', 'completed', 'failed')",
            name="ck_experiments_status",
        ),
    )
    op.create_index("ix_experiments_task_id_id", "experiments", ["task_id", "id"])
    op.create_index(
        "ix_experiments_task_id_status_id", "experiments", ["task_id", "status", "id"]
    )


def downgrade() -> None:
    """Destructively drop application tables in child-first order."""
    op.drop_table("experiments")
    op.drop_table("tasks")
    op.drop_table("projects")
