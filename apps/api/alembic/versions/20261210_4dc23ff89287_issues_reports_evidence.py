"""issues reports evidence

Revision ID: 4dc23ff89287
Revises: ed030df87fe7
Create Date: 2026-12-10 10:00:22.992866

"""

from collections.abc import Sequence

import geoalchemy2
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "4dc23ff89287"
down_revision: str | Sequence[str] | None = "ed030df87fe7"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        "issues",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("title", sa.String(length=140), nullable=False),
        sa.Column("category_id", sa.Integer(), nullable=False),
        sa.Column("area_id", sa.Integer(), nullable=True),
        sa.Column(
            "status",
            sa.Enum(
                "submitted",
                "under_review",
                "confirmed",
                "acknowledged",
                "assigned",
                "in_progress",
                "resolution_submitted",
                "verified_resolved",
                "watching",
                "closed",
                "rejected",
                name="issue_status",
            ),
            nullable=False,
        ),
        sa.Column(
            "visibility", sa.Enum("public", "limited", "hidden", name="visibility"), nullable=False
        ),
        sa.Column(
            "precise_point",
            geoalchemy2.types.Geometry(
                geometry_type="POINT",
                srid=4326,
                dimension=2,
                spatial_index=False,
                from_text="ST_GeomFromEWKT",
                name="geometry",
                nullable=False,
            ),
            nullable=False,
        ),
        sa.Column(
            "public_point",
            geoalchemy2.types.Geometry(
                geometry_type="POINT",
                srid=4326,
                dimension=2,
                spatial_index=False,
                from_text="ST_GeomFromEWKT",
                name="geometry",
                nullable=False,
            ),
            nullable=False,
        ),
        sa.Column("severity", sa.SmallInteger(), nullable=False),
        sa.Column("confidence", sa.SmallInteger(), nullable=False),
        sa.Column("hazard_flags", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("report_count", sa.Integer(), nullable=False),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "last_observed_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["area_id"], ["areas.id"], name=op.f("fk_issues_area_id_areas")),
        sa.ForeignKeyConstraint(
            ["category_id"], ["categories.id"], name=op.f("fk_issues_category_id_categories")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_issues")),
    )
    op.create_index(op.f("ix_issues_area_id"), "issues", ["area_id"], unique=False)
    op.create_index(
        "ix_issues_precise_point",
        "issues",
        ["precise_point"],
        unique=False,
        postgresql_using="gist",
    )
    op.create_index(
        "ix_issues_public_point", "issues", ["public_point"], unique=False, postgresql_using="gist"
    )
    op.create_index(
        "ix_issues_status_category_updated",
        "issues",
        ["status", "category_id", "updated_at"],
        unique=False,
    )
    op.create_table(
        "issue_events",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("issue_id", sa.Integer(), nullable=False),
        sa.Column("actor_id", sa.Uuid(), nullable=True),
        sa.Column("actor_role", sa.String(length=20), nullable=True),
        sa.Column("type", sa.String(length=60), nullable=False),
        sa.Column("from_status", sa.String(length=30), nullable=True),
        sa.Column("to_status", sa.String(length=30), nullable=True),
        sa.Column("reason", sa.String(length=500), nullable=True),
        sa.Column("data", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["actor_id"],
            ["users.id"],
            name=op.f("fk_issue_events_actor_id_users"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["issue_id"],
            ["issues.id"],
            name=op.f("fk_issue_events_issue_id_issues"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_issue_events")),
    )
    op.create_index(
        "ix_issue_events_issue_created", "issue_events", ["issue_id", "created_at"], unique=False
    )
    op.create_table(
        "reports",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("issue_id", sa.Integer(), nullable=False),
        sa.Column("reporter_id", sa.Uuid(), nullable=False),
        sa.Column("category_id", sa.Integer(), nullable=False),
        sa.Column(
            "observation_type",
            sa.Enum("new", "still_present", "looks_fixed", "got_worse", name="observation_type"),
            nullable=False,
        ),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column(
            "precise_point",
            geoalchemy2.types.Geometry(
                geometry_type="POINT",
                srid=4326,
                dimension=2,
                spatial_index=False,
                from_text="ST_GeomFromEWKT",
                name="geometry",
                nullable=False,
            ),
            nullable=False,
        ),
        sa.Column("hazard_flags", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column(
            "visibility", sa.Enum("public", "limited", "hidden", name="visibility"), nullable=False
        ),
        sa.Column(
            "moderation_state",
            sa.Enum("unreviewed", "approved", "held", "rejected", name="moderation_state"),
            nullable=False,
        ),
        sa.Column("pii_flags", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("idempotency_key", sa.Uuid(), nullable=False),
        sa.Column("link_reason", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["category_id"], ["categories.id"], name=op.f("fk_reports_category_id_categories")
        ),
        sa.ForeignKeyConstraint(
            ["issue_id"], ["issues.id"], name=op.f("fk_reports_issue_id_issues")
        ),
        sa.ForeignKeyConstraint(
            ["reporter_id"], ["users.id"], name=op.f("fk_reports_reporter_id_users")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_reports")),
        sa.UniqueConstraint(
            "reporter_id", "idempotency_key", name="uq_reports_reporter_idempotency"
        ),
    )
    op.create_index(op.f("ix_reports_issue_id"), "reports", ["issue_id"], unique=False)
    op.create_index(
        "ix_reports_precise_point",
        "reports",
        ["precise_point"],
        unique=False,
        postgresql_using="gist",
    )
    op.create_index(
        "ix_reports_reporter_created", "reports", ["reporter_id", "created_at"], unique=False
    )
    op.create_table(
        "evidence",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("report_id", sa.Integer(), nullable=True),
        sa.Column("uploader_id", sa.Uuid(), nullable=False),
        sa.Column(
            "evidence_type",
            sa.Enum("observation", "resolution", name="evidence_type"),
            nullable=False,
        ),
        sa.Column("storage_key", sa.String(length=300), nullable=False),
        sa.Column("media_type", sa.String(length=40), nullable=False),
        sa.Column("bytes", sa.Integer(), nullable=False),
        sa.Column("width", sa.Integer(), nullable=False),
        sa.Column("height", sa.Integer(), nullable=False),
        sa.Column("sha256", sa.String(length=64), nullable=False),
        sa.Column("provenance", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("hidden", sa.Boolean(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["report_id"],
            ["reports.id"],
            name=op.f("fk_evidence_report_id_reports"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["uploader_id"], ["users.id"], name=op.f("fk_evidence_uploader_id_users")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_evidence")),
    )
    op.create_index(op.f("ix_evidence_report_id"), "evidence", ["report_id"], unique=False)
    op.create_index(op.f("ix_evidence_sha256"), "evidence", ["sha256"], unique=False)
    op.create_index(op.f("ix_evidence_uploader_id"), "evidence", ["uploader_id"], unique=False)


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_index(op.f("ix_evidence_uploader_id"), table_name="evidence")
    op.drop_index(op.f("ix_evidence_sha256"), table_name="evidence")
    op.drop_index(op.f("ix_evidence_report_id"), table_name="evidence")
    op.drop_table("evidence")
    op.drop_index("ix_reports_reporter_created", table_name="reports")
    op.drop_index("ix_reports_precise_point", table_name="reports", postgresql_using="gist")
    op.drop_index(op.f("ix_reports_issue_id"), table_name="reports")
    op.drop_table("reports")
    op.drop_index("ix_issue_events_issue_created", table_name="issue_events")
    op.drop_table("issue_events")
    op.drop_index("ix_issues_status_category_updated", table_name="issues")
    op.drop_index("ix_issues_public_point", table_name="issues", postgresql_using="gist")
    op.drop_index("ix_issues_precise_point", table_name="issues", postgresql_using="gist")
    op.drop_index(op.f("ix_issues_area_id"), table_name="issues")
    op.drop_table("issues")
    for name in (
        "evidence_type",
        "moderation_state",
        "observation_type",
        "visibility",
        "issue_status",
    ):
        sa.Enum(name=name).drop(op.get_bind(), checkfirst=True)
