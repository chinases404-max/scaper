"""initial schema

Revision ID: 0001_initial
Revises:
Create Date: 2026-03-19
"""
from __future__ import annotations

from alembic import op
import sqlalchemy as sa


revision = "0001_initial"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column("email", sa.String(length=255), nullable=False),
        sa.Column("full_name", sa.String(length=255), nullable=True),
        sa.Column("phone", sa.String(length=64), nullable=True),
        sa.Column("resume_url", sa.Text(), nullable=True),
        sa.Column("experience_years", sa.Integer(), nullable=True),
        sa.Column("skills", sa.JSON(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_users_email", "users", ["email"])

    op.create_table(
        "site_configs",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("name", sa.String(length=64), nullable=False),
        sa.Column("domain", sa.String(length=255), nullable=False),
        sa.Column("base_url", sa.Text(), nullable=False),
        sa.Column("rate_limit_per_minute", sa.Integer(), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_site_configs_name", "site_configs", ["name"], unique=True)
    op.create_index("ix_site_configs_domain", "site_configs", ["domain"], unique=True)

    op.create_table(
        "search_queries",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("site_config_id", sa.Integer(), sa.ForeignKey("site_configs.id"), nullable=False),
        sa.Column("filters_json", sa.JSON(), nullable=False),
        sa.Column("query_hash", sa.String(length=128), nullable=False),
        sa.Column("search_url", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("last_used_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_search_queries_site_config_id", "search_queries", ["site_config_id"])
    op.create_index("ix_search_queries_query_hash", "search_queries", ["query_hash"], unique=True)

    op.create_table(
        "templates",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("search_query_id", sa.Integer(), sa.ForeignKey("search_queries.id"), nullable=True),
        sa.Column("site_config_id", sa.Integer(), sa.ForeignKey("site_configs.id"), nullable=True),
        sa.Column("domain", sa.String(length=255), nullable=True),
        sa.Column("template_type", sa.String(length=32), nullable=False),
        sa.Column("template_json", sa.JSON(), nullable=False),
        sa.Column("confidence", sa.Float(), nullable=True),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("last_verified", sa.DateTime(timezone=True), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_templates_search_query_id", "templates", ["search_query_id"])
    op.create_index("ix_templates_site_config_id", "templates", ["site_config_id"])
    op.create_index("ix_templates_domain", "templates", ["domain"])
    op.create_index("ix_templates_template_type", "templates", ["template_type"])
    op.create_index("ix_templates_last_verified", "templates", ["last_verified"])
    op.create_index("ix_template_lookup", "templates", ["search_query_id", "template_type", "is_active"])
    op.create_index("ix_template_domain_lookup", "templates", ["domain", "template_type", "is_active"])

    op.create_table(
        "job_listings",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("search_query_id", sa.Integer(), sa.ForeignKey("search_queries.id"), nullable=False),
        sa.Column("url", sa.Text(), nullable=False),
        sa.Column("normalized_url", sa.Text(), nullable=False),
        sa.Column("job_hash", sa.String(length=64), nullable=False),
        sa.Column("title", sa.String(length=255), nullable=True),
        sa.Column("company", sa.String(length=255), nullable=True),
        sa.Column("location", sa.String(length=255), nullable=True),
        sa.Column("classification", sa.String(length=64), nullable=False),
        sa.Column("is_external", sa.Boolean(), nullable=False),
        sa.Column("external_domain", sa.String(length=255), nullable=True),
        sa.Column("priority_score", sa.Float(), nullable=False),
        sa.Column("discovered_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_job_listings_search_query_id", "job_listings", ["search_query_id"])
    op.create_index("ix_job_listings_normalized_url", "job_listings", ["normalized_url"])
    op.create_index("ix_job_listings_job_hash", "job_listings", ["job_hash"])
    op.create_index("ix_job_dedupe", "job_listings", ["search_query_id", "job_hash"], unique=True)

    op.create_table(
        "applications",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("session_id", sa.String(length=64), nullable=False),
        sa.Column("user_id", sa.String(length=64), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("job_listing_id", sa.Integer(), sa.ForeignKey("job_listings.id"), nullable=False),
        sa.Column("template_id", sa.Integer(), sa.ForeignKey("templates.id"), nullable=True),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("error", sa.Text(), nullable=True),
        sa.Column("captcha_encountered", sa.Boolean(), nullable=False),
        sa.Column("proxy_used", sa.String(length=255), nullable=True),
        sa.Column("retries", sa.Integer(), nullable=False),
        sa.Column("resume_state", sa.JSON(), nullable=True),
        sa.Column("attempted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("submitted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_applications_session_id", "applications", ["session_id"])
    op.create_index("ix_applications_user_id", "applications", ["user_id"])
    op.create_index("ix_applications_job_listing_id", "applications", ["job_listing_id"])
    op.create_index("ix_applications_template_id", "applications", ["template_id"])
    op.create_index("ix_applications_status", "applications", ["status"])
    op.create_index("ix_application_resume", "applications", ["session_id", "status"])


def downgrade() -> None:
    op.drop_table("applications")
    op.drop_table("job_listings")
    op.drop_table("templates")
    op.drop_table("search_queries")
    op.drop_table("site_configs")
    op.drop_table("users")

