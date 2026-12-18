"""record whether a real model or the mock answered each AI review"""
import sqlalchemy as sa
from alembic import op

revision = '0002'
down_revision = '0001'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column('ai_reviews', sa.Column('source', sa.String(length=15), nullable=False, server_default=''))
    # Older reviews: the mock always used the name "mock-rules (no AI)".
    op.execute("UPDATE ai_reviews SET source = CASE WHEN model LIKE 'mock-rules%' THEN 'mock' ELSE 'model' END "
               "WHERE model <> ''")


def downgrade() -> None:
    op.drop_column('ai_reviews', 'source')
