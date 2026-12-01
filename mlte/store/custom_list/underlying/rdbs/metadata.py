"""Definition of the metadata (DB schema) for the custom list store."""

from __future__ import annotations

import sqlalchemy
from sqlalchemy import ForeignKey
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

from mlte.custom_list.custom_list_names import CustomListName


class DBBase(DeclarativeBase):
    """Base class for DB table classes."""

    pass


class DBCustomListEntry(DBBase):
    __tablename__ = "custom_list_entry"

    id: Mapped[int] = mapped_column(primary_key=True)
    list_name: Mapped[CustomListName] = mapped_column(
        sqlalchemy.Enum(
            CustomListName,
            values_callable=lambda t: [str(item.value) for item in t],
        )
    )
    name: Mapped[str]
    description: Mapped[str]

    parent_id: Mapped[int | None] = mapped_column(
        ForeignKey("custom_list_entry.id"), nullable=True
    )
    parent: Mapped[DBCustomListEntry | None] = relationship(remote_side=[id])
    children: Mapped[list[DBCustomListEntry]] = relationship(
        back_populates="parent", cascade="all, delete-orphan"
    )

    def __repr__(self) -> str:
        return f"CustomListEntry(id={self.id!r}, list_name={self.list_name!r}, name={self.name!r}, description={self.description!r}), parent={self.parent}"
