"""Definition of the metadata (DB schema) for the artifact store."""

from __future__ import annotations

from typing import TYPE_CHECKING

import sqlalchemy
from sqlalchemy import BigInteger, ForeignKey, UniqueConstraint
from sqlalchemy.orm import (
    DeclarativeBase,
    Mapped,
    mapped_column,
    relationship,
)

from mlte.artifact.type import ArtifactType

# Needed to avoid circular import issues from relationships between tables classes.
if TYPE_CHECKING:
    from mlte.store.artifact.underlying.rdbs.card_metadata import (
        DBNegotiationCard,
    )
    from mlte.store.artifact.underlying.rdbs.evidence_metadata import DBEvidence
    from mlte.store.artifact.underlying.rdbs.report_metadata import DBReport
    from mlte.store.artifact.underlying.rdbs.result_metadata import (
        DBTestResults,
    )
    from mlte.store.artifact.underlying.rdbs.suite_metadata import DBTestSuite
else:
    DBNegotiationCard = "DBNegotiationCard"
    DBTestSuite = "DBTestSuite"
    DBTestResults = "DBTestResults"
    DBReport = "DBReport"
    DBEvidence = "DBEvidence"


class DBBase(DeclarativeBase):
    """Base class for DB table classes."""

    @classmethod
    def get_id_column(cls):
        """Method to simplify access to id column, useful for ForeignKeys."""
        return cls.__table__.c.id


# -------------------------------------------------------------------------
# Structural Elements
# -------------------------------------------------------------------------


class DBModel(DBBase):
    __tablename__ = "model"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str]

    versions: Mapped[list[DBVersion]] = relationship(
        back_populates="model", cascade="all, delete-orphan"
    )
    artifacts: Mapped[list[DBArtifact]] = relationship(
        back_populates="model", cascade="all, delete-orphan"
    )

    __table_args__ = (UniqueConstraint("name", name="_model_identifier_uc"),)

    def __repr__(self) -> str:
        return f"Model(id={self.id!r}, name={self.name!r}, versions={self.versions})"


class DBVersion(DBBase):
    __tablename__ = "version"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str]
    model_id = mapped_column(ForeignKey("model.id"))

    model: Mapped[DBModel] = relationship(back_populates="versions")

    __table_args__ = (
        UniqueConstraint("name", "model_id", name="_version_model_ids_uc"),
    )

    def __repr__(self) -> str:
        return f"Version(id={self.id!r}, name={self.name!r})"


# -------------------------------------------------------------------------
# General Artifact Elements
# -------------------------------------------------------------------------


class DBArtifact(DBBase):
    __tablename__ = "artifact"

    id: Mapped[int] = mapped_column(primary_key=True)
    identifier: Mapped[str]
    timestamp: Mapped[int | None] = mapped_column(BigInteger)
    username: Mapped[str | None]
    level: Mapped[str]

    version_id: Mapped[int | None] = mapped_column(
        ForeignKey(DBVersion.get_id_column())
    )
    model_id: Mapped[int | None] = mapped_column(
        ForeignKey(DBModel.get_id_column())
    )

    type: Mapped[ArtifactType] = mapped_column(
        sqlalchemy.Enum(
            ArtifactType,
            values_callable=lambda t: [str(item.value) for item in t],
        )
    )
    version: Mapped[DBVersion | None] = relationship()
    model: Mapped[DBModel | None] = relationship()

    body_negotiation_card: Mapped[DBNegotiationCard | None] = relationship(
        back_populates="artifact", cascade="all, delete-orphan"
    )
    body_test_suite: Mapped[DBTestSuite | None] = relationship(
        back_populates="artifact", cascade="all, delete-orphan"
    )
    body_evidence: Mapped[DBEvidence | None] = relationship(
        back_populates="artifact", cascade="all, delete-orphan"
    )
    body_test_results: Mapped[DBTestResults | None] = relationship(
        back_populates="artifact", cascade="all, delete-orphan"
    )
    body_report: Mapped[DBReport | None] = relationship(
        back_populates="artifact", cascade="all, delete-orphan"
    )

    def __repr__(self) -> str:
        return f"Artifact(id={self.id!r}, identifier={self.identifier!r}, timestamp={self.timestamp!r}, type={self.type!r})"
