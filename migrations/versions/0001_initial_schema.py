"""Create the initial CRIS-BNTU schema.

Revision ID: 0001_initial
Revises:
"""
from alembic import op
import sqlalchemy as sa

revision = "0001_initial"
down_revision = None
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "authors",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("full_name", sa.String(length=300), nullable=False),
        sa.Column("name_variants", sa.String(length=600), nullable=True),
        sa.Column("orcid", sa.String(length=64), nullable=True),
        sa.Column("openalex_id", sa.String(length=64), nullable=True),
        sa.Column("scopus_id", sa.String(length=64), nullable=True),
        sa.Column("elibrary_id", sa.String(length=64), nullable=True),
        sa.Column("affiliation", sa.String(length=300), nullable=True),
        sa.Column("h_index_scopus", sa.Integer(), nullable=True),
        sa.Column("h_index_openalex", sa.Integer(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_authors_full_name", "authors", ["full_name"])
    op.create_index("ix_authors_orcid", "authors", ["orcid"])
    op.create_index("ix_authors_openalex_id", "authors", ["openalex_id"], unique=True)
    op.create_index("ix_authors_scopus_id", "authors", ["scopus_id"])
    op.create_index("ix_authors_elibrary_id", "authors", ["elibrary_id"])

    op.create_table(
        "publications",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("title", sa.String(length=1000), nullable=False),
        sa.Column("year", sa.Integer(), nullable=True),
        sa.Column("doi", sa.String(length=255), nullable=True),
        sa.Column("source_name", sa.String(length=500), nullable=True),
        sa.Column("pub_type", sa.String(length=100), nullable=True),
        sa.Column("cited_by_count", sa.Integer(), nullable=True),
        sa.Column("open_access", sa.Boolean(), nullable=True),
        sa.Column("openalex_id", sa.String(length=64), nullable=True),
        sa.Column("scopus_id", sa.String(length=64), nullable=True),
        sa.Column("elibrary_id", sa.String(length=64), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_publications_title", "publications", ["title"])
    op.create_index("ix_publications_year", "publications", ["year"])
    op.create_index("ix_publications_doi", "publications", ["doi"])
    op.create_index("ix_publications_source_name", "publications", ["source_name"])
    op.create_index("ix_publications_pub_type", "publications", ["pub_type"])
    op.create_index("ix_publications_openalex_id", "publications", ["openalex_id"], unique=True)
    op.create_index("ix_publications_scopus_id", "publications", ["scopus_id"])
    op.create_index("ix_publications_elibrary_id", "publications", ["elibrary_id"])

    op.create_table(
        "author_publication",
        sa.Column("author_id", sa.Integer(), nullable=False),
        sa.Column("publication_id", sa.Integer(), nullable=False),
        sa.Column("author_position", sa.Integer(), nullable=True),
        sa.Column("corresponding", sa.Boolean(), nullable=True),
        sa.ForeignKeyConstraint(["author_id"], ["authors.id"]),
        sa.ForeignKeyConstraint(["publication_id"], ["publications.id"]),
        sa.PrimaryKeyConstraint("author_id", "publication_id"),
    )

    op.create_table(
        "import_runs",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("source", sa.String(length=50), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=True),
        sa.Column("params", sa.String(length=500), nullable=True),
        sa.Column("created_count", sa.Integer(), nullable=True),
        sa.Column("updated_count", sa.Integer(), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("started_at", sa.DateTime(), nullable=True),
        sa.Column("finished_at", sa.DateTime(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_import_runs_source", "import_runs", ["source"])
    op.create_index("ix_import_runs_status", "import_runs", ["status"])


def downgrade():
    op.drop_index("ix_import_runs_status", table_name="import_runs")
    op.drop_index("ix_import_runs_source", table_name="import_runs")
    op.drop_table("import_runs")
    op.drop_table("author_publication")
    op.drop_index("ix_publications_elibrary_id", table_name="publications")
    op.drop_index("ix_publications_scopus_id", table_name="publications")
    op.drop_index("ix_publications_openalex_id", table_name="publications")
    op.drop_index("ix_publications_pub_type", table_name="publications")
    op.drop_index("ix_publications_source_name", table_name="publications")
    op.drop_index("ix_publications_doi", table_name="publications")
    op.drop_index("ix_publications_year", table_name="publications")
    op.drop_index("ix_publications_title", table_name="publications")
    op.drop_table("publications")
    op.drop_index("ix_authors_elibrary_id", table_name="authors")
    op.drop_index("ix_authors_scopus_id", table_name="authors")
    op.drop_index("ix_authors_openalex_id", table_name="authors")
    op.drop_index("ix_authors_orcid", table_name="authors")
    op.drop_index("ix_authors_full_name", table_name="authors")
    op.drop_table("authors")
