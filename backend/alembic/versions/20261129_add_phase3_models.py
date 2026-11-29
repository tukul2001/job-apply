"""add_phase3_models - Portal skills, Templates, and Sync

Revision ID: 20261129_phase3_models
Revises: 20261128_integration_models
Create Date: 2026-11-29 08:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '20261129_phase3_models'
down_revision: Union[str, Sequence[str], None] = '20261128_integration_models'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    # Portal Skills table
    op.create_table('portal_skills',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('user_id', sa.Integer(), nullable=False),
        sa.Column('name', sa.String(), nullable=False),
        sa.Column('description', sa.Text(), nullable=True),
        sa.Column('config', sa.JSON(), nullable=False),
        sa.Column('portal_type', sa.String(), nullable=False),
        sa.Column('supports_search', sa.Boolean(), nullable=False, server_default='1'),
        sa.Column('supports_details', sa.Boolean(), nullable=False, server_default='1'),
        sa.Column('requires_auth', sa.Boolean(), nullable=False, server_default='0'),
        sa.Column('is_active', sa.Boolean(), nullable=False, server_default='1'),
        sa.Column('last_synced_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('last_error', sa.String(), nullable=True),
        sa.Column('version', sa.String(), nullable=False, server_default='1.0.0'),
        sa.Column('tags', sa.JSON(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=True),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_portal_skills_user_id'), 'portal_skills', ['user_id'], unique=False)
    op.create_index(op.f('ix_portal_skills_portal_type'), 'portal_skills', ['portal_type'], unique=False)
    op.create_index(op.f('ix_portal_skills_name'), 'portal_skills', ['name'], unique=False)

    # Template Registry table
    op.create_table('template_registry',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('user_id', sa.Integer(), nullable=False),
        sa.Column('name', sa.String(), nullable=False),
        sa.Column('template_type', sa.String(), nullable=False),
        sa.Column('content', sa.Text(), nullable=False),
        sa.Column('content_format', sa.String(), nullable=False, server_default='text'),
        sa.Column('is_default', sa.Boolean(), nullable=False, server_default='0'),
        sa.Column('supported_variables', sa.JSON(), nullable=True),
        sa.Column('description', sa.String(), nullable=True),
        sa.Column('preview_enabled', sa.Boolean(), nullable=False, server_default='1'),
        sa.Column('version', sa.String(), nullable=False, server_default='1.0.0'),
        sa.Column('is_active', sa.Boolean(), nullable=False, server_default='1'),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=True),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_template_registry_user_id'), 'template_registry', ['user_id'], unique=False)
    op.create_index(op.f('ix_template_registry_template_type'), 'template_registry', ['template_type'], unique=False)
    op.create_index(op.f('ix_template_registry_name'), 'template_registry', ['name'], unique=False)

    # Notion Sync Config table
    op.create_table('notion_sync_configs',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('user_id', sa.Integer(), nullable=False),
        sa.Column('access_token', sa.String(), nullable=True),
        sa.Column('database_id', sa.String(), nullable=True),
        sa.Column('last_synced_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('sync_enabled', sa.Boolean(), nullable=False, server_default='0'),
        sa.Column('sync_frequency_minutes', sa.Integer(), nullable=False, server_default='60'),
        sa.Column('include_applied', sa.Boolean(), nullable=False, server_default='1'),
        sa.Column('include_interview', sa.Boolean(), nullable=False, server_default='1'),
        sa.Column('last_sync_status', sa.String(), nullable=True),
        sa.Column('last_error', sa.String(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=True),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_notion_sync_configs_user_id'), 'notion_sync_configs', ['user_id'], unique=True)

    # Gmail Sync Config table
    op.create_table('gmail_sync_configs',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('user_id', sa.Integer(), nullable=False),
        sa.Column('refresh_token', sa.String(), nullable=True),
        sa.Column('access_token', sa.String(), nullable=True),
        sa.Column('sync_inbox', sa.Boolean(), nullable=False, server_default='1'),
        sa.Column('sync_labels', sa.JSON(), nullable=True),
        sa.Column('label_ids', sa.JSON(), nullable=True),
        sa.Column('query_filter', sa.String(), nullable=False, server_default='in:inbox'),
        sa.Column('sync_enabled', sa.Boolean(), nullable=False, server_default='0'),
        sa.Column('sync_frequency_minutes', sa.Integer(), nullable=False, server_default='60'),
        sa.Column('last_synced_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('last_error', sa.String(), nullable=True),
        sa.Column('token_expires_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=True),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_gmail_sync_configs_user_id'), 'gmail_sync_configs', ['user_id'], unique=True)

    # Sync Jobs table
    op.create_table('sync_jobs',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('user_id', sa.Integer(), nullable=False),
        sa.Column('sync_type', sa.String(), nullable=False),
        sa.Column('status', sa.String(), nullable=False, server_default='pending'),
        sa.Column('job_ids_processed', sa.JSON(), nullable=True),
        sa.Column('messages_synced', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('started_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('completed_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('error_message', sa.String(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=True),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_sync_jobs_user_id'), 'sync_jobs', ['user_id'], unique=False)
    op.create_index(op.f('ix_sync_jobs_sync_type'), 'sync_jobs', ['sync_type'], unique=False)

    # Add foreign key from jobs to portal_skills
    op.add_column('jobs', sa.Column('portal_skill_id', sa.Integer(), nullable=True))
    op.create_foreign_key(
        'fk_jobs_portal_skill',
        'jobs', 'portal_skills',
        ['portal_skill_id'], ['id'],
        ondelete='SET NULL'
    )
    op.create_index(op.f('ix_jobs_portal_skill_id'), 'jobs', ['portal_skill_id'], unique=False)


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_index(op.f('ix_jobs_portal_skill_id'), table_name='jobs')
    op.drop_constraint('fk_jobs_portal_skill', 'jobs', type_='foreignkey')
    op.drop_column('jobs', 'portal_skill_id')

    op.drop_index(op.f('ix_sync_jobs_sync_type'), table_name='sync_jobs')
    op.drop_index(op.f('ix_sync_jobs_user_id'), table_name='sync_jobs')
    op.drop_table('sync_jobs')

    op.drop_index(op.f('ix_gmail_sync_configs_user_id'), table_name='gmail_sync_configs')
    op.drop_table('gmail_sync_configs')

    op.drop_index(op.f('ix_notion_sync_configs_user_id'), table_name='notion_sync_configs')
    op.drop_table('notion_sync_configs')

    op.drop_index(op.f('ix_template_registry_name'), table_name='template_registry')
    op.drop_index(op.f('ix_template_registry_template_type'), table_name='template_registry')
    op.drop_index(op.f('ix_template_registry_user_id'), table_name='template_registry')
    op.drop_table('template_registry')

    op.drop_index(op.f('ix_portal_skills_name'), table_name='portal_skills')
    op.drop_index(op.f('ix_portal_skills_portal_type'), table_name='portal_skills')
    op.drop_index(op.f('ix_portal_skills_user_id'), table_name='portal_skills')
    op.drop_table('portal_skills')