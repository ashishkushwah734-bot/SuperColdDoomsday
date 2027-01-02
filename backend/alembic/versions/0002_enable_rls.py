"""Enable PostgreSQL Row Level Security across public MedRecon tables.

Revision ID: 0002_enable_rls
Revises: 0001_initial_schema
Create Date: 2027-01-02 00:00:00
"""

from alembic import op

revision = "0002_enable_rls"
down_revision = "0001_initial_schema"
branch_labels = None
depends_on = None

_PUBLIC_TABLES = (
    "alembic_version",
    "users",
    "refresh_tokens",
    "audit_jobs",
    "audit_pages",
    "extracted_line_items",
    "audit_findings",
    "audit_event_logs",
    "nppa_ceilings",
    "cghs_packages",
)


def upgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name != "postgresql":
        return
    for table_name in _PUBLIC_TABLES:
        op.execute(f'ALTER TABLE "public"."{table_name}" ENABLE ROW LEVEL SECURITY;')


def downgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name != "postgresql":
        return
    for table_name in _PUBLIC_TABLES:
        op.execute(f'ALTER TABLE "public"."{table_name}" DISABLE ROW LEVEL SECURITY;')
