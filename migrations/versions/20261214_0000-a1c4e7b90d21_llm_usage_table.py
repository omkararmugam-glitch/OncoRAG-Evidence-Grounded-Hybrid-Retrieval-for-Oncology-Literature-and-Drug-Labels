"""llm usage table

Revision ID: a1c4e7b90d21
Revises: f93c3d504a8b
"""
from __future__ import annotations

from alembic import op
import sqlalchemy as sa


revision = 'a1c4e7b90d21'
down_revision = 'f93c3d504a8b'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        'llm_usage',
        sa.Column('id', sa.Integer(), autoincrement=True, primary_key=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('request_id', sa.String(length=64), nullable=False),
        sa.Column('rag_mode', sa.String(length=20), nullable=False),
        sa.Column('provider', sa.String(length=50), nullable=False),
        sa.Column('model', sa.String(length=100), nullable=False),
        sa.Column('answer_cached', sa.Boolean(), nullable=False),
        sa.Column('calls', sa.Integer(), nullable=False),
        sa.Column('cache_hits', sa.Integer(), nullable=False),
        sa.Column('retries', sa.Integer(), nullable=False),
        sa.Column('provider_failed', sa.Integer(), nullable=False),
        sa.Column('input_tokens', sa.Integer(), nullable=True),
        sa.Column('output_tokens', sa.Integer(), nullable=True),
        sa.Column('estimated_cost_usd', sa.Float(), nullable=False),
        sa.Column('latency_ms', sa.Float(), nullable=False),
    )
    op.create_index('ix_llm_usage_created_at', 'llm_usage', ['created_at'])


def downgrade() -> None:
    op.drop_index('ix_llm_usage_created_at', table_name='llm_usage')
    op.drop_table('llm_usage')
