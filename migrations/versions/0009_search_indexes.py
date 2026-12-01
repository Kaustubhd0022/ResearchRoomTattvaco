"""search indexes (PostgreSQL trigram)

Milestone 10 performance: library and passage search use ILIKE '%term%', which
cannot use B-tree indexes. On PostgreSQL, GIN trigram indexes (pg_trgm) let these
queries use an index. SQLite: no-op (workspace scale; see docs/reviews/milestone-10.md
for measurements).

These indexes are intentionally not declared in core/models.py (they are
PostgreSQL-specific); migrations/env.py and the drift test ignore the ix_trgm_* names.

Revision ID: 0009
Revises: 0008
Create Date: 2026-12-01
"""
from typing import Sequence, Union

from alembic import op

revision: str = '0009'
down_revision: Union[str, Sequence[str], None] = '0008'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

TRGM_INDEXES = [
    ("ix_trgm_document_chunks_text", "document_chunks", "text_content"),
    ("ix_trgm_evidence_excerpt", "evidence", "excerpt"),
    ("ix_trgm_claims_text", "claims", "claim_text"),
    ("ix_trgm_sources_title", "sources", "title"),
    ("ix_trgm_dossiers_content", "dossiers", "content_markdown"),
]


def upgrade() -> None:
    if op.get_context().dialect.name != "postgresql":
        return
    # Needs CREATE privilege on the database (managed services such as RDS, Cloud SQL
    # and Azure allow pg_trgm for the database owner).
    op.execute("CREATE EXTENSION IF NOT EXISTS pg_trgm")
    for name, table, column in TRGM_INDEXES:
        op.execute(f"CREATE INDEX IF NOT EXISTS {name} ON {table} USING gin ({column} gin_trgm_ops)")


def downgrade() -> None:
    if op.get_context().dialect.name != "postgresql":
        return
    for name, _, _ in TRGM_INDEXES:
        op.execute(f"DROP INDEX IF EXISTS {name}")
