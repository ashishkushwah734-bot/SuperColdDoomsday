"""Initial MedRecon AI PostgreSQL schema.

Revision ID: 0001_initial_schema
Revises:
Create Date: 2027-01-01 00:00:00
"""

from alembic import op
import sqlalchemy as sa

revision = "0001_initial_schema"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("email", sa.String(length=320), nullable=False),
        sa.Column("password_hash", sa.String(length=255), nullable=False),
        sa.Column("role", sa.String(length=32), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("email"),
    )
    op.create_index("ix_users_email", "users", ["email"])

    op.create_table(
        "refresh_tokens",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("token_hash", sa.String(length=128), nullable=False),
        sa.Column("family_id", sa.Uuid(), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("token_hash"),
    )
    op.create_index("ix_refresh_tokens_token_hash", "refresh_tokens", ["token_hash"])
    op.create_index("ix_refresh_tokens_family_id", "refresh_tokens", ["family_id"])
    op.create_index("ix_refresh_tokens_user_expires", "refresh_tokens", ["user_id", "expires_at"])

    op.create_table(
        "audit_jobs",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("idempotency_key", sa.String(length=128), nullable=True),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("stage_label", sa.String(length=120), nullable=False),
        sa.Column("progress_pct", sa.Integer(), nullable=False),
        sa.Column("total_pages", sa.Integer(), nullable=False),
        sa.Column("processed_pages", sa.Integer(), nullable=False),
        sa.Column("facility_context", sa.JSON(), nullable=False),
        sa.Column("dpdp_consent_accepted", sa.Boolean(), nullable=False),
        sa.Column("bill_total_inr", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("flagged_amount_inr", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("report_payload", sa.JSON(), nullable=True),
        sa.Column("error_message", sa.String(length=500), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("purged_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_audit_jobs_user_created", "audit_jobs", ["user_id", "created_at"])
    op.create_index("ix_audit_jobs_user_idem", "audit_jobs", ["user_id", "idempotency_key"])
    op.create_index("ix_audit_jobs_expires_purged", "audit_jobs", ["expires_at", "purged_at"])
    op.create_index("ix_audit_jobs_status", "audit_jobs", ["status"])

    op.create_table(
        "audit_pages",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("job_id", sa.Uuid(), nullable=False),
        sa.Column("page_index", sa.Integer(), nullable=False),
        sa.Column("doc_role", sa.String(length=32), nullable=False),
        sa.Column("raw_object_key", sa.String(length=512), nullable=False),
        sa.Column("cleaned_object_key", sa.String(length=512), nullable=True),
        sa.Column("blur_score", sa.Float(), nullable=False),
        sa.Column("glare_ratio", sa.Float(), nullable=False),
        sa.Column("quality_ok", sa.Boolean(), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("width_px", sa.Integer(), nullable=False),
        sa.Column("height_px", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(["job_id"], ["audit_jobs.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_audit_pages_job_index", "audit_pages", ["job_id", "page_index"], unique=True)

    op.create_table(
        "extracted_line_items",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("job_id", sa.Uuid(), nullable=False),
        sa.Column("page_index", sa.Integer(), nullable=False),
        sa.Column("line_index", sa.Integer(), nullable=False),
        sa.Column("raw_description", sa.String(length=500), nullable=False),
        sa.Column("service_date", sa.String(length=32), nullable=True),
        sa.Column("category", sa.String(length=64), nullable=False),
        sa.Column("qty_raw", sa.String(length=64), nullable=True),
        sa.Column("unit_rate_raw", sa.String(length=64), nullable=True),
        sa.Column("tax_raw", sa.String(length=64), nullable=True),
        sa.Column("line_total_raw", sa.String(length=64), nullable=True),
        sa.Column("bbox", sa.JSON(), nullable=False),
        sa.Column("confidence", sa.Float(), nullable=False),
        sa.ForeignKeyConstraint(["job_id"], ["audit_jobs.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_extracted_job_page",
        "extracted_line_items",
        ["job_id", "page_index", "line_index"],
    )

    op.create_table(
        "audit_findings",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("job_id", sa.Uuid(), nullable=False),
        sa.Column("category", sa.String(length=64), nullable=False),
        sa.Column("title", sa.String(length=240), nullable=False),
        sa.Column("polite_question", sa.Text(), nullable=False),
        sa.Column("impact_inr", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("confidence", sa.Float(), nullable=False),
        sa.Column("is_statutory_nppa", sa.Boolean(), nullable=False),
        sa.Column("is_advisory_cghs", sa.Boolean(), nullable=False),
        sa.Column("evidence", sa.JSON(), nullable=False),
        sa.ForeignKeyConstraint(["job_id"], ["audit_jobs.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_audit_findings_job_id", "audit_findings", ["job_id"])

    op.create_table(
        "audit_event_logs",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=True),
        sa.Column("job_id", sa.Uuid(), nullable=True),
        sa.Column("event_type", sa.String(length=64), nullable=False),
        sa.Column("request_id", sa.String(length=64), nullable=True),
        sa.Column("details", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_audit_event_logs_user_id", "audit_event_logs", ["user_id"])
    op.create_index("ix_audit_event_logs_job_id", "audit_event_logs", ["job_id"])
    op.create_index("ix_audit_event_logs_created", "audit_event_logs", ["created_at"])

    op.create_table(
        "nppa_ceilings",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("item_code", sa.String(length=64), nullable=False),
        sa.Column("generic_name", sa.String(length=255), nullable=False),
        sa.Column("normalized_name", sa.String(length=255), nullable=False),
        sa.Column("category", sa.String(length=64), nullable=False),
        sa.Column("ceiling_price_inr", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("unit_label", sa.String(length=64), nullable=False),
        sa.Column("gst_applicable_pct", sa.Numeric(precision=5, scale=2), nullable=False),
        sa.Column("dpco_notification_ref", sa.String(length=128), nullable=False),
        sa.Column("effective_date", sa.String(length=32), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("item_code"),
    )
    op.create_index("ix_nppa_ceilings_normalized_name", "nppa_ceilings", ["normalized_name"])

    op.create_table(
        "cghs_packages",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("cghs_code", sa.String(length=64), nullable=False),
        sa.Column("procedure_name", sa.String(length=255), nullable=False),
        sa.Column("normalized_name", sa.String(length=255), nullable=False),
        sa.Column("specialty", sa.String(length=128), nullable=False),
        sa.Column("base_rate_tier_x_inr", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("tier_y_multiplier", sa.Numeric(precision=5, scale=3), nullable=False),
        sa.Column("tier_z_multiplier", sa.Numeric(precision=5, scale=3), nullable=False),
        sa.Column("non_nabh_discount_pct", sa.Numeric(precision=5, scale=2), nullable=False),
        sa.Column("ward_general_adj_pct", sa.Numeric(precision=5, scale=2), nullable=False),
        sa.Column("ward_private_adj_pct", sa.Numeric(precision=5, scale=2), nullable=False),
        sa.Column("om_reference", sa.String(length=128), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("cghs_code"),
    )
    op.create_index("ix_cghs_packages_normalized_name", "cghs_packages", ["normalized_name"])


def downgrade() -> None:
    op.drop_table("cghs_packages")
    op.drop_table("nppa_ceilings")
    op.drop_table("audit_event_logs")
    op.drop_table("audit_findings")
    op.drop_table("extracted_line_items")
    op.drop_table("audit_pages")
    op.drop_table("audit_jobs")
    op.drop_table("refresh_tokens")
    op.drop_table("users")
