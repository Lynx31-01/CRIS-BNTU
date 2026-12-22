"""Create the BNTU faculty staff registry.

Revision ID: 0003_faculty_staff
Revises: 0002_source_records
"""
from alembic import op
import sqlalchemy as sa

revision = "0003_faculty_staff"
down_revision = "0002_source_records"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "faculty_staff",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("author_id", sa.Integer(), nullable=True),
        sa.Column("full_name_short", sa.String(length=200), nullable=False),
        sa.Column("norm_key", sa.String(length=200), nullable=False),
        sa.Column("faculty_raw", sa.String(length=250), nullable=False),
        sa.Column("faculty_abbr", sa.String(length=32), nullable=False),
        sa.Column("department", sa.String(length=300), nullable=False),
        sa.Column("position_raw", sa.String(length=200), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("source_list", sa.String(length=100), nullable=False),
        sa.Column("source_row_key", sa.String(length=120), nullable=False),
        sa.Column("match_status", sa.String(length=20), nullable=False, server_default="unmatched"),
        sa.Column("match_candidates", sa.JSON(), nullable=True),
        sa.Column("matched_at", sa.DateTime(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=True),
        sa.Column("updated_at", sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(["author_id"], ["authors.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("source_list", "source_row_key", name="uq_faculty_staff_source_row"),
    )
    op.create_index("ix_faculty_staff_author_id", "faculty_staff", ["author_id"])
    op.create_index("ix_faculty_staff_full_name_short", "faculty_staff", ["full_name_short"])
    op.create_index("ix_faculty_staff_norm_key", "faculty_staff", ["norm_key"])
    op.create_index("ix_faculty_staff_faculty_raw", "faculty_staff", ["faculty_raw"])
    op.create_index("ix_faculty_staff_faculty_abbr", "faculty_staff", ["faculty_abbr"])
    op.create_index("ix_faculty_staff_department", "faculty_staff", ["department"])
    op.create_index("ix_faculty_staff_is_active", "faculty_staff", ["is_active"])
    op.create_index("ix_faculty_staff_match_status", "faculty_staff", ["match_status"])


def downgrade():
    op.drop_index("ix_faculty_staff_match_status", table_name="faculty_staff")
    op.drop_index("ix_faculty_staff_is_active", table_name="faculty_staff")
    op.drop_index("ix_faculty_staff_department", table_name="faculty_staff")
    op.drop_index("ix_faculty_staff_faculty_abbr", table_name="faculty_staff")
    op.drop_index("ix_faculty_staff_faculty_raw", table_name="faculty_staff")
    op.drop_index("ix_faculty_staff_norm_key", table_name="faculty_staff")
    op.drop_index("ix_faculty_staff_full_name_short", table_name="faculty_staff")
    op.drop_index("ix_faculty_staff_author_id", table_name="faculty_staff")
    op.drop_table("faculty_staff")
