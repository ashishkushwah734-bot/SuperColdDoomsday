-- Reference PostgreSQL 16 schema matching backend/app/db/models.py and Alembic 0001.

CREATE TABLE IF NOT EXISTS users (
    id UUID PRIMARY KEY,
    email VARCHAR(320) NOT NULL UNIQUE,
    password_hash VARCHAR(255) NOT NULL,
    role VARCHAR(32) NOT NULL DEFAULT 'user',
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS refresh_tokens (
    id UUID PRIMARY KEY,
    user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    token_hash VARCHAR(128) NOT NULL UNIQUE,
    family_id UUID NOT NULL,
    expires_at TIMESTAMPTZ NOT NULL,
    revoked_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS ix_refresh_tokens_user_expires ON refresh_tokens (user_id, expires_at);

CREATE TABLE IF NOT EXISTS audit_jobs (
    id UUID PRIMARY KEY,
    user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    idempotency_key VARCHAR(128),
    status VARCHAR(32) NOT NULL DEFAULT 'queued',
    stage_label VARCHAR(120) NOT NULL DEFAULT 'Preparing your documents...',
    progress_pct INTEGER NOT NULL DEFAULT 0,
    total_pages INTEGER NOT NULL DEFAULT 0,
    processed_pages INTEGER NOT NULL DEFAULT 0,
    facility_context JSONB NOT NULL DEFAULT '{}'::jsonb,
    dpdp_consent_accepted BOOLEAN NOT NULL DEFAULT TRUE,
    bill_total_inr NUMERIC(12, 2) NOT NULL DEFAULT 0.00,
    flagged_amount_inr NUMERIC(12, 2) NOT NULL DEFAULT 0.00,
    report_payload JSONB,
    error_message VARCHAR(500),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    expires_at TIMESTAMPTZ NOT NULL,
    purged_at TIMESTAMPTZ
);

CREATE INDEX IF NOT EXISTS ix_audit_jobs_user_created ON audit_jobs (user_id, created_at DESC);
CREATE INDEX IF NOT EXISTS ix_audit_jobs_user_idem ON audit_jobs (user_id, idempotency_key);
CREATE INDEX IF NOT EXISTS ix_audit_jobs_expires_purged ON audit_jobs (expires_at, purged_at);
CREATE INDEX IF NOT EXISTS ix_audit_jobs_status ON audit_jobs (status);

CREATE TABLE IF NOT EXISTS audit_pages (
    id UUID PRIMARY KEY,
    job_id UUID NOT NULL REFERENCES audit_jobs(id) ON DELETE CASCADE,
    page_index INTEGER NOT NULL,
    doc_role VARCHAR(32) NOT NULL DEFAULT 'itemized_bill',
    raw_object_key VARCHAR(512) NOT NULL,
    cleaned_object_key VARCHAR(512),
    blur_score DOUBLE PRECISION NOT NULL DEFAULT 0.0,
    glare_ratio DOUBLE PRECISION NOT NULL DEFAULT 0.0,
    quality_ok BOOLEAN NOT NULL DEFAULT TRUE,
    status VARCHAR(32) NOT NULL DEFAULT 'queued',
    width_px INTEGER NOT NULL DEFAULT 0,
    height_px INTEGER NOT NULL DEFAULT 0,
    UNIQUE (job_id, page_index)
);

CREATE TABLE IF NOT EXISTS extracted_line_items (
    id UUID PRIMARY KEY,
    job_id UUID NOT NULL REFERENCES audit_jobs(id) ON DELETE CASCADE,
    page_index INTEGER NOT NULL,
    line_index INTEGER NOT NULL,
    raw_description VARCHAR(500) NOT NULL,
    service_date VARCHAR(32),
    category VARCHAR(64) NOT NULL DEFAULT 'other',
    qty_raw VARCHAR(64),
    unit_rate_raw VARCHAR(64),
    tax_raw VARCHAR(64),
    line_total_raw VARCHAR(64),
    bbox JSONB NOT NULL,
    confidence DOUBLE PRECISION NOT NULL DEFAULT 0.0
);

CREATE INDEX IF NOT EXISTS ix_extracted_job_page ON extracted_line_items (job_id, page_index, line_index);

CREATE TABLE IF NOT EXISTS audit_findings (
    id UUID PRIMARY KEY,
    job_id UUID NOT NULL REFERENCES audit_jobs(id) ON DELETE CASCADE,
    category VARCHAR(64) NOT NULL,
    title VARCHAR(240) NOT NULL,
    polite_question TEXT NOT NULL,
    impact_inr NUMERIC(12, 2) NOT NULL DEFAULT 0.00,
    confidence DOUBLE PRECISION NOT NULL DEFAULT 1.0,
    is_statutory_nppa BOOLEAN NOT NULL DEFAULT FALSE,
    is_advisory_cghs BOOLEAN NOT NULL DEFAULT FALSE,
    evidence JSONB NOT NULL DEFAULT '[]'::jsonb
);

CREATE INDEX IF NOT EXISTS ix_audit_findings_job_id ON audit_findings (job_id);

CREATE TABLE IF NOT EXISTS audit_event_logs (
    id UUID PRIMARY KEY,
    user_id UUID,
    job_id UUID,
    event_type VARCHAR(64) NOT NULL,
    request_id VARCHAR(64),
    details JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS ix_audit_event_logs_created ON audit_event_logs (created_at DESC);

CREATE TABLE IF NOT EXISTS nppa_ceilings (
    id SERIAL PRIMARY KEY,
    item_code VARCHAR(64) NOT NULL UNIQUE,
    generic_name VARCHAR(255) NOT NULL,
    normalized_name VARCHAR(255) NOT NULL,
    category VARCHAR(64) NOT NULL,
    ceiling_price_inr NUMERIC(12, 2) NOT NULL,
    unit_label VARCHAR(64) NOT NULL,
    gst_applicable_pct NUMERIC(5, 2) NOT NULL DEFAULT 5.00,
    dpco_notification_ref VARCHAR(128) NOT NULL,
    effective_date VARCHAR(32) NOT NULL
);

CREATE INDEX IF NOT EXISTS ix_nppa_ceilings_normalized ON nppa_ceilings (normalized_name);

CREATE TABLE IF NOT EXISTS cghs_packages (
    id SERIAL PRIMARY KEY,
    cghs_code VARCHAR(64) NOT NULL UNIQUE,
    procedure_name VARCHAR(255) NOT NULL,
    normalized_name VARCHAR(255) NOT NULL,
    specialty VARCHAR(128) NOT NULL,
    base_rate_tier_x_inr NUMERIC(12, 2) NOT NULL,
    tier_y_multiplier NUMERIC(5, 3) NOT NULL DEFAULT 0.900,
    tier_z_multiplier NUMERIC(5, 3) NOT NULL DEFAULT 0.800,
    non_nabh_discount_pct NUMERIC(5, 2) NOT NULL DEFAULT 15.00,
    ward_general_adj_pct NUMERIC(5, 2) NOT NULL DEFAULT -5.00,
    ward_private_adj_pct NUMERIC(5, 2) NOT NULL DEFAULT 5.00,
    om_reference VARCHAR(128) NOT NULL
);

CREATE INDEX IF NOT EXISTS ix_cghs_packages_normalized ON cghs_packages (normalized_name);
