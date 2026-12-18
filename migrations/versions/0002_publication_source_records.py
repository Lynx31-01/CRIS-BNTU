"""Store source-specific publication identifiers and metrics.

Revision ID: 0002_source_records
Revises: 0001_initial
"""
from alembic import op
import sqlalchemy as sa

revision = "0002_source_records"
down_revision = "0001_initial"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "publication_source_records",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("publication_id", sa.Integer(), nullable=False),
        sa.Column("source", sa.String(length=30), nullable=False),
        sa.Column("external_id", sa.String(length=255), nullable=False),
        sa.Column("identifier_type", sa.String(length=30), nullable=False),
        sa.Column("cited_by_count", sa.Integer(), nullable=True),
        sa.Column("source_url", sa.String(length=1000), nullable=True),
        sa.Column("raw_data", sa.JSON(), nullable=True),
        sa.Column("first_seen_at", sa.DateTime(), nullable=True),
        sa.Column("last_seen_at", sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(
            ["publication_id"],
            ["publications.id"],
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "source",
            "external_id",
            name="uq_publication_source_external_id",
        ),
    )
    op.create_index(
        "ix_publication_source_records_publication_id",
        "publication_source_records",
        ["publication_id"],
    )
    op.create_index(
        "ix_publication_source_records_source",
        "publication_source_records",
        ["source"],
    )


def downgrade():
    op.drop_index(
        "ix_publication_source_records_source",
        table_name="publication_source_records",
    )
    op.drop_index(
        "ix_publication_source_records_publication_id",
        table_name="publication_source_records",
    )
    op.drop_table("publication_source_records")
