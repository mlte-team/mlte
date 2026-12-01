"""Definition of the metadata (DB schema) for the user store."""

from __future__ import annotations

import sqlalchemy
from sqlalchemy import ForeignKey, UniqueConstraint
from sqlalchemy.orm import (
    DeclarativeBase,
    Mapped,
    mapped_column,
    relationship,
)

from mlte.user.model import MethodType, RoleType


class DBBase(DeclarativeBase):
    """Base class for DB table classes."""

    pass


class DBUser(DBBase):
    __tablename__ = "user"

    id: Mapped[int] = mapped_column(primary_key=True)
    username: Mapped[str]
    email: Mapped[str | None]
    full_name: Mapped[str | None]
    hashed_password: Mapped[str]
    disabled: Mapped[bool] = mapped_column(default=False)

    # role_type_id: Mapped[int | None] = mapped_column(ForeignKey("role_type.id"))
    role_type: Mapped[RoleType] = mapped_column(
        sqlalchemy.Enum(
            RoleType, values_callable=lambda t: [str(item.value) for item in t]
        )
    )

    groups: Mapped[list[DBGroup]] = relationship(
        "DBGroup", secondary="user_group", back_populates="users"
    )

    __table_args__ = (UniqueConstraint("username", name="_username"),)

    def __repr__(self) -> str:
        return f"User(id={self.id!r}, username={self.username!r}, email={self.email!r}, name={self.full_name}, disabled={self.disabled!r})"


class DBUserGroup(DBBase):
    __tablename__ = "user_group"

    user_id: Mapped[int] = mapped_column(
        ForeignKey("user.id"), primary_key=True
    )
    group_id: Mapped[int] = mapped_column(
        ForeignKey("group.id"), primary_key=True
    )


class DBGroup(DBBase):
    __tablename__ = "group"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str]

    users: Mapped[list[DBUser]] = relationship(
        DBUser, secondary="user_group", back_populates="groups"
    )
    permissions: Mapped[list[DBPermission]] = relationship(
        "DBPermission", secondary="group_permission", back_populates="groups"
    )

    __table_args__ = (UniqueConstraint("name", name="_group_name"),)

    def __repr__(self) -> str:
        return f"Group(id={self.id!r}, name={self.name!r}, permissions={self.permissions!r})"


class DBGroupPermission(DBBase):
    __tablename__ = "group_permission"

    group_id: Mapped[int] = mapped_column(
        ForeignKey("group.id"), primary_key=True
    )
    permission_id: Mapped[int] = mapped_column(
        ForeignKey("permission.id"), primary_key=True
    )


class DBPermission(DBBase):
    __tablename__ = "permission"

    id: Mapped[int] = mapped_column(primary_key=True)
    resource_type: Mapped[str]
    resource_id: Mapped[str | None]

    method_type: Mapped[MethodType] = mapped_column(
        sqlalchemy.Enum(
            MethodType,
            values_callable=lambda t: [str(item.value) for item in t],
        )
    )

    groups: Mapped[list[DBGroup]] = relationship(
        DBGroup,
        secondary="group_permission",
        back_populates="permissions",
        cascade="all",
    )

    def __repr__(self) -> str:
        return f"Permission(id={self.id!r}, resource_type={self.resource_type}, resource_id={self.resource_id!r}, method={self.method_type})"
