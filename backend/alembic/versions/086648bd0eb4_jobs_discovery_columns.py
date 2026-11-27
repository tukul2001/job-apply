"""jobs discovery columns

Revision ID: 086648bd0eb4
Revises: 4cb518f7e177
Create Date: 2026-11-27 06:54:23.266816

Batch mode so the foreign key works on SQLite (table copy-and-move);
on PostgreSQL the same operations execute natively.
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '086648bd0eb4'
down_revision: Union[str, Sequence[str], None] = '4cb518f7e177'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    with op.batch_alter_table('jobs') as batch_op:
        batch_op.add_column(sa.Column('user_id', sa.Integer(), nullable=True))
        batch_op.add_column(sa.Column('remote', sa.Boolean(), nullable=True, server_default=sa.false()))
        batch_op.add_column(sa.Column('updated_at', sa.DateTime(timezone=True), nullable=True))
        batch_op.create_index(op.f('ix_jobs_user_id'), ['user_id'], unique=False)
        batch_op.create_foreign_key('fk_jobs_user_id', 'users', ['user_id'], ['id'])
        batch_op.drop_index(op.f('ix_jobs_external_id'))
        batch_op.create_index(op.f('ix_jobs_external_id'), ['external_id'], unique=False)


def downgrade() -> None:
    """Downgrade schema."""
    with op.batch_alter_table('jobs') as batch_op:
        batch_op.drop_constraint('fk_jobs_user_id', type_='foreignkey')
        batch_op.drop_index(op.f('ix_jobs_user_id'))
        batch_op.drop_index(op.f('ix_jobs_external_id'))
        batch_op.create_index(op.f('ix_jobs_external_id'), ['external_id'], unique=True)
        batch_op.drop_column('updated_at')
        batch_op.drop_column('remote')
        batch_op.drop_column('user_id')
