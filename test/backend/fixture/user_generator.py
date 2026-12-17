"""Set up for store fixtures in API state."""

from __future__ import annotations

from mlte.store.user.policy import Policy
from mlte.store.user.store_session import UserStoreSession
from mlte.user import passwords
from mlte.user.model import (
    Group,
    MethodType,
    Permission,
    ResourceType,
    RoleType,
    UserWithPassword,
)

TEST_ADMIN_USERNAME = "admin_user"
TEST_API_USERNAME = "api_user"
TEST_API_PASS = "api_pass"  # Note that this needs to be used, as it will be the only password to work for the API.
TEST_API_HASHED_PASS = passwords.hash_password(TEST_API_PASS)
"""User and passwords added to test the API."""

FAKE_ID = "fake_id"
"""A fake id used for testing resources without permissions."""


def build_admin_user() -> UserWithPassword:
    """The default admin user."""
    return build_test_user(username=TEST_ADMIN_USERNAME, role=RoleType.ADMIN)


def build_test_user(
    username: str = TEST_API_USERNAME,
    password: str = TEST_API_PASS,
    role: RoleType | None = None,
    groups: list[Group] | None = None,
) -> UserWithPassword:
    """Creaters a test user."""
    test_user = UserWithPassword(username=username, password=password)
    if role:
        test_user.role = role
    if groups:
        test_user.groups = groups
    return test_user


def get_test_users_with_read_permissions(
    resource_type: ResourceType, resource_id: str | None = None
) -> list[UserWithPassword]:
    """Get a list of users that have permissions to read from different sources."""
    users = [
        build_test_user(role=RoleType.ADMIN),
        build_test_user(groups=Policy(resource_type).groups),
        build_test_user(
            groups=Policy(
                resource_type, edit_group=False, create_group=False
            ).groups
        ),
    ]

    # Add user with all permissions for this type/id, and one with only read permissions.
    if resource_id is not None:
        users.append(
            build_test_user(groups=Policy(resource_type, resource_id).groups)
        )
        users.append(
            build_test_user(
                groups=Policy(
                    resource_type,
                    resource_id,
                    edit_group=False,
                    create_group=False,
                ).groups
            )
        )

    return users


def get_test_users_with_write_permissions(
    resource_type: ResourceType, resource_id: str | None = None
) -> list[UserWithPassword]:
    """Get a list of users that have permissions to write from different sources."""
    users = [
        build_test_user(role=RoleType.ADMIN),
        build_test_user(groups=Policy(resource_type).groups),
        build_test_user(groups=Policy(resource_type, read_group=False).groups),
    ]

    if resource_id is not None:
        users.append(
            build_test_user(groups=Policy(resource_type, resource_id).groups)
        )
        users.append(
            build_test_user(
                groups=Policy(
                    resource_type, resource_id, read_group=False
                ).groups
            )
        )

    return users


def get_test_users_with_no_read_permissions(
    resource_type: ResourceType, resource_id: str | None = None
) -> list[UserWithPassword]:
    """Get a list of users that do not have permissions to read from different sources."""
    users = [
        build_test_user(),
        build_test_user(groups=Policy(resource_type, read_group=False).groups),
    ]

    # Add user with the opposite permission, and with appropriate ones but for wrong id.
    fake_id = FAKE_ID
    if resource_id is not None:
        users.append(
            build_test_user(
                groups=Policy(
                    resource_type, resource_id, read_group=False
                ).groups
            )
        )
        users.append(
            build_test_user(
                groups=Policy(resource_type, resource_id=fake_id).groups
            )
        )

    return users


def get_test_users_with_no_write_permissions(
    resource_type: ResourceType, resource_id: str | None = None
) -> list[UserWithPassword]:
    """Get a list of users that do not have permissions to write from different sources."""
    users = [
        build_test_user(),
        build_test_user(
            groups=Policy(
                resource_type, edit_group=False, create_group=False
            ).groups
        ),
    ]

    fake_id = FAKE_ID
    if resource_id is not None:
        users.append(
            build_test_user(
                groups=Policy(
                    resource_type,
                    resource_id,
                    edit_group=False,
                    create_group=False,
                ).groups
            )
        )
        users.append(
            build_test_user(
                groups=Policy(resource_type, resource_id=fake_id).groups
            )
        )

    return users


def get_test_group() -> Group:
    """Helper to get a group structure."""
    group_name = "g1"
    test_user = Group(name=group_name, permissions=get_default_permissions())
    return test_user


def setup_test_group(user_store: UserStoreSession):
    """Helper to set up groups."""
    user_store.group_mapper.create(get_test_group())


def get_default_permissions() -> list[Permission]:
    """Helper to get some of the default permissions."""
    permissions: list[Permission] = []
    for resource_type in ResourceType:
        permissions.append(
            Permission(resource_type=resource_type, method=MethodType.GET)
        )
    return permissions


def get_test_permissions() -> list[Permission]:
    """Helper to get a group structure."""
    p1 = Permission(
        resource_type=ResourceType.MODEL,
        resource_id="mod1",
        method=MethodType.GET,
    )
    p2 = Permission(
        resource_type=ResourceType.MODEL,
        resource_id="mod1",
        method=MethodType.POST,
    )
    return [p1, p2]
