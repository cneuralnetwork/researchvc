"""pgvector embedding column and full-text search index (PostgreSQL only)

Revision ID: 0002
Revises: 0001
"""
from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    if op.get_bind().dialect.name != "postgresql":
        return
    op.execute("CREATE EXTENSION IF NOT EXISTS vector")
    op.execute("ALTER TABLE embeddings ADD COLUMN IF NOT EXISTS embedding vector(256)")
    op.execute("CREATE INDEX IF NOT EXISTS ix_embeddings_hnsw ON embeddings USING hnsw (embedding vector_cosine_ops)")
    op.execute("CREATE INDEX IF NOT EXISTS ix_entity_versions_fts ON entity_versions "
               "USING gin (to_tsvector('english', search_text))")
    op.execute("CREATE INDEX IF NOT EXISTS ix_commits_fts ON commits USING gin (to_tsvector('english', message))")


def downgrade() -> None:
    if op.get_bind().dialect.name != "postgresql":
        return
    op.execute("DROP INDEX IF EXISTS ix_commits_fts")
    op.execute("DROP INDEX IF EXISTS ix_entity_versions_fts")
    op.execute("DROP INDEX IF EXISTS ix_embeddings_hnsw")
    op.execute("ALTER TABLE embeddings DROP COLUMN IF EXISTS embedding")
