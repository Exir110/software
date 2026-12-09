"""learning rhythm: focus sessions and forward-compatible columns

Revision ID: 0002_learning_rhythm
Revises: 0001_initial
Create Date: 2026-12-09
"""

from alembic import op
import sqlalchemy as sa

revision = "0002_learning_rhythm"
down_revision = "0001_initial"
branch_labels = None
depends_on = None


def _column_names(table: str) -> set[str]:
    inspector = sa.inspect(op.get_bind())
    if table not in inspector.get_table_names():
        return set()
    return {column["name"] for column in inspector.get_columns(table)}


def upgrade() -> None:
    inspector = sa.inspect(op.get_bind())
    tables = set(inspector.get_table_names())

    if "focus_sessions" not in tables:
        op.create_table(
            "focus_sessions",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("user_id", sa.Integer(), nullable=False),
            sa.Column("task_id", sa.Integer(), nullable=True),
            sa.Column("planned_minutes", sa.Integer(), nullable=False, server_default="25"),
            sa.Column("actual_minutes", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("ended_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("note", sa.Text(), nullable=False, server_default=""),
            sa.Column(
                "created_at",
                sa.DateTime(timezone=True),
                nullable=False,
                server_default=sa.func.now(),
            ),
            sa.ForeignKeyConstraint(["task_id"], ["study_tasks.id"]),
            sa.ForeignKeyConstraint(["user_id"], ["users.id"]),
            sa.PrimaryKeyConstraint("id"),
        )
        op.create_index("ix_focus_sessions_user_id", "focus_sessions", ["user_id"])
        op.create_index("ix_focus_sessions_task_id", "focus_sessions", ["task_id"])
        op.create_index("ix_focus_sessions_started_at", "focus_sessions", ["started_at"])

    record_columns = _column_names("study_records")
    if "source" not in record_columns:
        op.add_column(
            "study_records",
            sa.Column("source", sa.String(length=16), nullable=False, server_default="manual"),
        )
    if "mastery_delta" not in record_columns:
        op.add_column("study_records", sa.Column("mastery_delta", sa.Float(), nullable=True))

    task_columns = _column_names("study_tasks")
    if "started_at" not in task_columns:
        op.add_column("study_tasks", sa.Column("started_at", sa.DateTime(timezone=True), nullable=True))
    if "accumulated_minutes" not in task_columns:
        op.add_column(
            "study_tasks",
            sa.Column("accumulated_minutes", sa.Integer(), nullable=False, server_default="0"),
        )

    knowledge_columns = _column_names("knowledge_points")
    if "owner_id" not in knowledge_columns:
        op.add_column("knowledge_points", sa.Column("owner_id", sa.Integer(), nullable=True))
        op.create_index("ix_knowledge_points_owner_id", "knowledge_points", ["owner_id"])


def downgrade() -> None:
    inspector = sa.inspect(op.get_bind())
    if "focus_sessions" in set(inspector.get_table_names()):
        op.drop_table("focus_sessions")
