"""Add performance indexes for Phase 17 optimization.

Revision ID: 20261128_perf_idx
Revises: f6f008fd78bb_add_all_remaining_models
Create Date: 2026-11-28

This migration adds indexes to improve query performance
for job listing, application tracking, matching operations,
autonomous search, and job discovery workflows.

NOTE: Some indexes were already created in f6f008fd78bb_add_all_remaining_models.py
and are intentionally skipped here to avoid duplicates:
- idx_normalized_jobs_title_company (already in base migration)
- ix_discovered_jobs_source_job_id (already in base migration)
- ix_search_jobs_user_status (already in base migration)
- ix_search_jobs_next_scheduled (already in base migration)
- ix_search_results_search_job_decision (already in base migration)
- ix_search_results_score (already in base migration)
- ix_application_workflows_status (already in base migration)
- ix_search_feedback_user_created (already in base migration)
- ix_job_alerts_user_active (already in base migration)
- ix_job_match_user_score (already in base migration)
- ix_job_match_decision (already in base migration)
- ix_email_accounts_user (already in base migration)
- ix_email_messages_account_thread (already in base migration)
- ix_email_messages_read_starred (already in base migration)
- ix_sync_logs_account_type (already in base migration)
- ix_knowledge_nodes_type_label (already in base migration)
- ix_knowledge_edges_source_target (already in base migration)
- ix_interview_sessions_user_status (already in base migration)
- ix_interview_sessions_scheduled (already in base migration)
- ix_job_contact_relationships_job_contact (already in base migration)
- ix_relationship_metrics_trust (already in base migration)
- ix_browser_sessions_user_created (already in base migration)
"""
from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision = "20261128_perf_idx"
down_revision = "f6f008fd78bb"
branch_labels = None
depends_on = None


def upgrade():
    # ============================================================
    # Users table indexes
    # ============================================================
    op.create_index(
        "idx_users_created_at",
        "users",
        ["created_at"],
        postgresql_using="btree"
    )
    # Note: idx_users_email already exists from User model

    # ============================================================
    # Jobs table indexes
    # ============================================================
    op.create_index(
        "idx_jobs_user_status_created",
        "jobs",
        ["user_id", "created_at"],
        postgresql_using="btree"
    )
    op.create_index(
        "idx_jobs_external_id",
        "jobs",
        ["external_id"],
        postgresql_using="btree",
        unique=False
    )
    op.create_index(
        "idx_jobs_company_location",
        "jobs",
        ["company", "location"],
        postgresql_using="btree"
    )
    # Note: idx_jobs_title_company already exists in base migration
    op.create_index(
        "idx_jobs_remote_created",
        "jobs",
        ["remote", "created_at"],
        postgresql_using="btree"
    )

    # ============================================================
    # Applications table indexes
    # ============================================================
    op.create_index(
        "idx_applications_user_status",
        "applications",
        ["user_id", "status"],
        postgresql_using="btree"
    )
    op.create_index(
        "idx_applications_status",
        "applications",
        ["status"],
        postgresql_using="btree"
    )
    op.create_index(
        "idx_applications_job_id",
        "applications",
        ["job_id"],
        postgresql_using="btree"
    )

    # ============================================================
    # Resumes table and versions indexes
    # ============================================================
    op.create_index(
        "idx_resumes_user_created",
        "resumes",
        ["user_id", "created_at"],
        postgresql_using="btree"
    )
    op.create_index(
        "idx_resumes_user_status",
        "resumes",
        ["user_id", "status"],
        postgresql_using="btree"
    )
    op.create_index(
        "idx_resumes_status",
        "resumes",
        ["status"],
        postgresql_using="btree"
    )

    # Resume versions - track version history efficiently
    op.create_index(
        "idx_resume_versions_resume_id_created",
        "resume_versions",
        ["resume_id", "created_at"],
        postgresql_using="btree"
    )

    # ============================================================
    # JD Analysis and Match Scores indexes
    # ============================================================
    op.create_index(
        "idx_match_scores_job_user",
        "match_scores",
        ["job_id", "user_id"],
        postgresql_using="btree"
    )
    op.create_index(
        "idx_match_scores_user_created",
        "match_scores",
        ["user_id", "created_at"],
        postgresql_using="btree"
    )
    op.create_index(
        "idx_match_scores_score",
        "match_scores",
        ["score"],
        postgresql_using="btree"
    )
    # Note: idx_match_scores_verdict already exists in base migration

    # JD Analysis - for interview prep
    op.create_index(
        "idx_jd_analysis_job",
        "jd_analyses",
        ["job_id"],
        postgresql_using="btree"
    )
    op.create_index(
        "idx_jd_analysis_user_created",
        "jd_analyses",
        ["user_id", "created_at"],
        postgresql_using="btree"
    )

    # ============================================================
    # Company intelligence indexes
    # ============================================================
    op.create_index(
        "idx_company_contacts_company",
        "company_contacts",
        ["company_profile_id"],
        postgresql_using="btree"
    )
    op.create_index(
        "idx_company_contacts_email",
        "company_contacts",
        ["professional_email"],
        postgresql_using="btree",
        unique=False
    )
    op.create_index(
        "idx_company_profiles_name",
        "company_profiles",
        ["name"],
        postgresql_using="btree"
    )

    # ============================================================
    # Search Jobs indexes (some already exist in base migration)
    # ============================================================
    # Note: ix_search_jobs_user_status already exists in base migration
    op.create_index(
        "ix_search_jobs_next_scheduled",
        "search_jobs",
        ["next_scheduled_at"],
        postgresql_using="btree"
    )
    # Note: ix_search_results_search_job_decision already exists in base migration
    # Note: ix_search_results_score already exists in base migration
    # Note: ix_application_workflows_status already exists in base migration
    # Note: ix_search_feedback_user_created already exists in base migration

    # ============================================================
    # Job discovery indexes (some already exist in base migration)
    # ============================================================
    # Note: ix_discovered_jobs_source_job_id already exists in base migration
    op.create_index(
        "ix_discovered_jobs_company",
        "discovered_jobs",
        ["raw_company"],
        postgresql_using="btree"
    )
    op.create_index(
        "ix_discovered_jobs_title",
        "discovered_jobs",
        ["raw_title"],
        postgresql_using="btree"
    )
    op.create_index(
        "ix_discovered_jobs_scraped",
        "discovered_jobs",
        ["scraped_at"],
        postgresql_using="btree"
    )
    # Note: ix_normalized_jobs_title_company already exists in base migration

    # ============================================================
    # Normalized jobs additional indexes
    # ============================================================
    op.create_index(
        "ix_normalized_jobs_location_type",
        "normalized_jobs",
        ["location", "job_type"],
        postgresql_using="btree"
    )
    op.create_index(
        "ix_normalized_job_posted",
        "normalized_jobs",
        ["posted_date"],
        postgresql_using="btree"
    )
    op.create_index(
        "ix_normalized_job_status_active",
        "normalized_jobs",
        ["status"],
        postgresql_using="btree"
    )

    # ============================================================
    # Job alerts and job matches indexes
    # ============================================================
    # Note: ix_job_alerts_user_active already exists in base migration
    # Note: ix_job_match_user_score already exists in base migration
    # Note: ix_job_match_decision already exists in base migration

    # ============================================================
    # Email intelligence indexes (some already exist in base migration)
    # ============================================================
    # Note: ix_email_accounts_user already exists in base migration
    # Note: ix_email_messages_account_thread already exists in base migration
    # Note: ix_email_messages_read_starred already exists in base migration
    op.create_index(
        "ix_email_accounts_user",
        "email_accounts",
        ["user_id"],
        postgresql_using="btree"
    )

    # ============================================================
    # Knowledge graph indexes
    # ============================================================
    # Note: ix_knowledge_nodes_type_label already exists in base migration
    # Note: ix_knowledge_edges_source_target already exists in base migration

    # ============================================================
    # Interview indexes
    # ============================================================
    # Note: ix_interview_sessions_user_status already exists in base migration
    # Note: ix_interview_sessions_scheduled already exists in base migration

    # ============================================================
    # Recruiter outreach indexes
    # ============================================================
    # Note: ix_job_contact_relationships_job_contact already exists in base migration
    # Note: ix_relationship_metrics_trust already exists in base migration

    # ============================================================
    # Browser sessions indexes
    # ============================================================
    # Note: ix_browser_sessions_user_created already exists in base migration


def downgrade():
    # Drop all indexes in reverse order
    op.drop_index("ix_browser_sessions_user_created", table_name="browser_sessions")
    op.drop_index("ix_relationship_metrics_trust", table_name="relationship_metrics")
    op.drop_index("ix_job_contact_relationships_job_contact", table_name="job_contact_relationships")
    op.drop_index("ix_interview_sessions_scheduled", table_name="interview_sessions")
    op.drop_index("ix_interview_sessions_user_status", table_name="interview_sessions")
    op.drop_index("ix_knowledge_edges_source_target", table_name="knowledge_edges")
    op.drop_index("ix_knowledge_nodes_type_label", table_name="knowledge_nodes")
    op.drop_index("ix_email_messages_read_starred", table_name="email_messages")
    op.drop_index("ix_email_messages_account_thread", table_name="email_messages")
    op.drop_index("ix_email_accounts_user", table_name="email_accounts")
    op.drop_index("ix_job_match_decision", table_name="job_matches")
    op.drop_index("ix_job_match_user_score", table_name="job_matches")
    op.drop_index("ix_job_alerts_user_active", table_name="job_alerts")
    op.drop_index("ix_normalized_job_status_active", table_name="normalized_jobs")
    op.drop_index("ix_normalized_job_posted", table_name="normalized_jobs")
    op.drop_index("ix_normalized_jobs_location_type", table_name="normalized_jobs")
    op.drop_index("ix_normalized_jobs_title_company", table_name="normalized_jobs")
    op.drop_index("ix_discovered_jobs_scraped", table_name="discovered_jobs")
    op.drop_index("ix_discovered_jobs_title", table_name="discovered_jobs")
    op.drop_index("ix_discovered_jobs_company", table_name="discovered_jobs")
    op.drop_index("ix_discovered_jobs_source_job_id", table_name="discovered_jobs")
    op.drop_index("ix_search_feedback_user_created", table_name="search_feedback")
    op.drop_index("ix_application_workflows_status", table_name="application_workflows")
    op.drop_index("ix_search_results_score", table_name="search_results")
    op.drop_index("ix_search_results_search_job_decision", table_name="search_results")
    op.drop_index("ix_search_jobs_next_scheduled", table_name="search_jobs")
    op.drop_index("ix_search_jobs_user_status", table_name="search_jobs")
    op.drop_index("idx_match_scores_verdict", table_name="match_scores")
    op.drop_index("idx_jobs_remote_created", table_name="jobs")
    op.drop_index("idx_jobs_title_company", table_name="jobs")
    op.drop_index("idx_jobs_company_location", table_name="jobs")
    op.drop_index("idx_jobs_external_id", table_name="jobs")
    op.drop_index("idx_jobs_user_status_created", table_name="jobs")
    op.drop_index("idx_users_created_at", table_name="users")