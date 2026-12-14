from datetime import datetime, timezone

from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()

author_publication = db.Table(
    "author_publication",
    db.Column("author_id", db.Integer, db.ForeignKey("authors.id"), primary_key=True),
    db.Column("publication_id", db.Integer, db.ForeignKey("publications.id"), primary_key=True),
    db.Column("author_position", db.Integer, default=0),
    db.Column("corresponding", db.Boolean, default=False),
)


class Author(db.Model):
    __tablename__ = "authors"

    id = db.Column(db.Integer, primary_key=True)
    full_name = db.Column(db.String(300), nullable=False, index=True)
    name_variants = db.Column(db.String(600))
    orcid = db.Column(db.String(64), index=True)
    openalex_id = db.Column(db.String(64), unique=True, index=True)
    scopus_id = db.Column(db.String(64), index=True)
    elibrary_id = db.Column(db.String(64), index=True)
    affiliation = db.Column(db.String(300))
    h_index_scopus = db.Column(db.Integer)
    h_index_openalex = db.Column(db.Integer)
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))

    publications = db.relationship(
        "Publication",
        secondary=author_publication,
        back_populates="authors",
        lazy="dynamic",
    )

    @property
    def publications_count(self):
        return self.publications.count()


class Publication(db.Model):
    __tablename__ = "publications"

    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(1000), nullable=False, index=True)
    year = db.Column(db.Integer, index=True)
    doi = db.Column(db.String(255), index=True)
    source_name = db.Column(db.String(500), index=True)
    pub_type = db.Column(db.String(100), index=True)
    cited_by_count = db.Column(db.Integer, default=0)
    open_access = db.Column(db.Boolean, default=False)
    openalex_id = db.Column(db.String(64), unique=True, index=True)
    scopus_id = db.Column(db.String(64), index=True)
    elibrary_id = db.Column(db.String(64), index=True)
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))

    authors = db.relationship(
        "Author",
        secondary=author_publication,
        back_populates="publications",
        order_by=author_publication.c.author_position,
    )


class ImportRun(db.Model):
    __tablename__ = "import_runs"

    id = db.Column(db.Integer, primary_key=True)
    source = db.Column(db.String(50), nullable=False, index=True)
    status = db.Column(db.String(20), default="running", index=True)
    params = db.Column(db.String(500))
    created_count = db.Column(db.Integer, default=0)
    updated_count = db.Column(db.Integer, default=0)
    error_message = db.Column(db.Text)
    started_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))
    finished_at = db.Column(db.DateTime)
