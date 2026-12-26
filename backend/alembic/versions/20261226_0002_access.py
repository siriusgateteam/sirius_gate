"""Share login limits and session revocations across API workers."""

import sqlalchemy as sa
from alembic import op

revision = '20261226_0002'
down_revision = '20260804_0001'


def upgrade() -> None:
    op.create_table(
        'revoked_tokens',
        sa.Column('jti', sa.String(64), primary_key=True),
        sa.Column('expires_at', sa.BigInteger(), nullable=False, index=True),
    )
    op.create_table(
        'login_buckets',
        sa.Column('source', sa.String(64), primary_key=True),
        sa.Column('expires_at', sa.BigInteger(), nullable=False, index=True),
        sa.Column('attempts', sa.Integer(), nullable=False),
    )


def downgrade() -> None:
    op.drop_table('login_buckets')
    op.drop_table('revoked_tokens')
