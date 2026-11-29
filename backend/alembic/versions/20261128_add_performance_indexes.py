"""Add performance indexes for Phase 17 optimization.

Revision ID: 20261128_perf_idx
Revises: f6f008fd78bb_add_all_remaining_models
Create Date: 2026-11-28

This migration adds indexes to improve query performance
for job listing, application tracking, matching operations,
autonomous search, and job discovery workflows.
"""
from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision = "20261128_perf_idx"
down_revision = "f6f008fd78bb_add_all_remaining_models"
branch_labels = None
depends_on = None


def upgrade():
    # ============================================================
    # Users table indexes
    # ============================================================
    op.create_index(
        "idx_users_email",
        "users",
        ["email"],
        postgresql_using="btree"
    )
    op.create_index(
        "idx_users_created_at",
        "users",
        ["created_at"],
        postgresql_using="btree"
    )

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
    op.create_index(
        "idx_jobs_title_company",
        "jobs",
        ["title", "company"],
        postgresql_using="btree"
    )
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
        "idx_applications_user_created",
        "applications",
        ["user_id", "created_at"],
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
    op.create_index(
        "idx_match_scores_verdict",
        "match_scores",
        ["verdict"],
        postgresql_using="btree"
    )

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
        ["company_id"],
        postgresql_using="btree"
    )
    op.create_index(
        "idx_company_contacts_email",
        "company_contacts",
        ["email"],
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
    # Autonomous search indexes
    # ============================================================
    op.create_index(
        "ix_autonomous_search_configs_user_id",
        "autonomous_search_configs",
        ["user_id"],
        postgresql_using="btree"
    )
    op.create_index(
        "ix_search_jobs_user_status",
        "search_jobs",
        ["user_id", "status"],
        postgresql_using="btree"
    )
    op.create_index(
        "ix_search_jobs_next_scheduled",
        "search_jobs",
        ["next_scheduled_at"],
        postgresql_using="btree"
    )
    op.create_index(
        "ix_search_results_search_job_decision",
        "search_results",
        ["search_job_id", "decision"],
        postgresql_using="btree"
    )
    op.create_index(
        "ix_search_results_score",
        "search_results",
        ["match_score"],
        postgresql_using="btree"
    )
    op.create_index(
        "ix_application_workflows_status",
        "application_workflows",
        ["status"],
        postgresql_using="btree"
    )
    op.create_index(
        "ix_search_feedback_user_created",
        "search_feedback",
        ["user_id", "created_at"],
        postgresql_using="btree"
    )

    # ============================================================
    # Job discovery indexes
    # ============================================================
    op.create_index(
        "ix_discovered_jobs_source_job_id",
        "discovered_jobs",
        ["source", "source_job_id"],
        postgresql_using="btree"
    )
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
    op.create_index(
        "ix_normalized_jobs_title_company",
        "normalized_jobs",
        ["title", "company_name"],
        postgresql_using="btree"
    )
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
    op.create_index(
        "ix_job_alerts_user_active",
        "job_alerts",
        ["user_id", "active"],
        postgresql_using="btree"
    )
    op.create_index(
        "ix_job_match_user_score",
        "job_matches",
        ["user_id", "overall_score"],
        postgresql_using="btree"
    )
    op.create_index(
        "ix_job_match_decision",
        "job_matches",
        ["decision"],
        postgresql_using="btree"
    )

    # ============================================================
    # Email intelligence indexes
    # ============================================================
    op.create_index(
        "ix_email_accounts_user",
        "email_accounts",
        ["user_id"],
        postgresql_using="btree"
    )
    op.create_index(
        "ix_email_messages_account_thread",
        "email_messages",
        ["account_id", "thread_id"],
        postgresql_using="btree"
    )
    op.create_index(
        "ix_email_messages_read_starred",
        "email_messages",
        ["read", "starred"],
        postgresql_using="btree"
    )
    op.create_index(
        "ix_sync_logs_account_type",
        "sync_logs",
        ["account_id", "sync_type"],
        postgresql_using="btree"
    )

    # ============================================================
    # Knowledge graph indexes
    # ============================================================
    op.create_index(
        "ix_knowledge_nodes_type_label",
        "knowledge_nodes",
        ["node_type", "label"],
        postgresql_using="btree"
    )
    op.create_index(
        "ix_knowledge_edges_source_target",
        "knowledge_edges",
        ["source_id", "target_id"],
        postgresql_using="btree"
    )

    # ============================================================
    # Interview indexes
    # ============================================================
    op.create_index(
        "ix_interview_sessions_user_status",
        "interview_sessions",
        ["user_id", "status"],
        postgresql_using="btree"
    )
    op.create_index(
        "ix_interview_sessions_scheduled",
        "interview_sessions",
        ["scheduled_at"],
        postgresql_using="btree"
    )

    # ============================================================
    # Recruiter outreach indexes
    # ============================================================
    op.create_index(
        "ix_job_contacts_company_contact",
        "job_contacts",
        ["company_id", "contact_id"],
        postgresql_using="btree"
    )
    op.create_index(
        "ix_relationship_metrics_trust",
        "relationship_metrics",
        ["trust_level"],
        postgresql_using="btree"
    )

    # ============================================================
    # Browser sessions indexes
    # ============================================================
    op.create_index(
        "ix_browser_sessions_user_created",
        "browser_sessions",
        ["user_id", "created_at"],
        postgresql_using="btree"
    )


def downgrade():
    # Drop all indexes in reverse order
    op.drop_index("ix_browser_sessions_user_created", table_name="browser_sessions")
    op.drop_index("ix_relationship_metrics_trust", table_name="relationship_metrics")
    op.drop_index("ix_job_contacts_company_contact", table_name="job_contacts")
    op.drop_index("ix_interview_sessions_scheduled", table_name="interview_sessions")
    op.drop_index("ix_interview_sessions_user_status", table_name="interview_sessions")
    op.drop_index("ix_knowledge_edges_source_target", table_name="knowledge_edges")
    op.drop_index("ix_knowledge_nodes_type_label", table_name="knowledge_nodes")
    op.drop_index("ix_sync_logs_account_type", table_name="sync_logs")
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
    op.drop_index("ix_autonomous_search_configs_user_id", table_name="autonomous_search_configs")
    op.drop_index("ix_company_profiles_name", table_name="company_profiles")
    op.drop_index("idx_company_contacts_email", table_name="company_contacts")
    op.drop_index("idx_company_contacts_company", table_name="company_contacts")
    op.drop_index("idx_jd_analysis_user_created", table_name="jd_analyses")
    op.drop_index("idx_jd_analysis_job", table_name="jd_analyses")
    op.drop_index("idx_match_scores_verdict", table_name="match_scores")
    op.drop_index("idx_match_scores_score", table_name="match_scores")
    op.drop_index("idx_match_scores_user_created", table_name="match_scores")
    op.drop_index("idx_match_scores_job_user", table_name="match_scores")
    op.drop_index("idx_resume_versions_resume_id_created", table_name="resume_versions")
    op.drop_index("idx_resumes_status", table_name="resumes")
    op.drop_index("idx_resumes_user_status", table_name="resumes")
    op.drop_index("idx_resumes_user_created", table_name="resumes")
    op.drop_index("idx_applications_job_id", table_name="applications")
    op.drop_index("idx_applications_status", table_name="applications")
    op.drop_index("idx_applications_user_created", table_name="applications")
    op.drop_index("idx_applications_user_status", table_name="applications")
    op.drop_index("idx_jobs_remote_created", table_name="jobs")
    op.drop_index("idx_jobs_title_company", table_name="jobs")
    op.drop_index("idx_jobs_company_location", table_name="jobs")
    op.drop_index("idx_jobs_external_id", table_name="jobs")
    op.drop_index("idx_jobs_user_status_created", table_name="jobs")
    op.drop_index("idx_users_created_at", table_name="users")
    op.drop_index("idx_users_email", table_name="users")