"""Fixtures for store export."""

from collections.abc import Iterable
from typing import Any
from unittest.mock import patch

import pytest

from mlte.artifact.type import ArtifactType
from mlte.custom_list.custom_list_names import CustomListName
from mlte.store.artifact.store import ArtifactStore
from mlte.store.catalog.catalog_group import CatalogStoreGroup
from mlte.store.custom_list.store import CustomListStore
from mlte.store.import_export.constants import (
    CARDS_KEY,
    CATALOG_KEY,
    CUSTOM_LISTS_KEY,
    MODELS_KEY,
    SUITES_KEY,
    USERS_KEY,
    VERSIONS_KEY,
)
from mlte.store.import_export.export_store import ExportSpec, _export
from mlte.store.user.store import UserStore
from mlte.store.user.store_session import ManagedUserSession
from mlte.user.model import RoleType, User
from test.backend.fixture.user_generator import build_test_user
from test.fixture.artifact import (
    CLASSIFICATION,
    PROBLEM_TYPE,
    QUALITY_ATTRIBUTE,
    ArtifactModelFactory,
)

CATALOG_TAGS = ["Computer Vision", "Image"]
ARTIFACT_CL_DEPENDENCIES = {
    CustomListName("problem_types"): {PROBLEM_TYPE},
    CustomListName("classification"): {CLASSIFICATION},
    CustomListName("quality_attributes"): {QUALITY_ATTRIBUTE},
}
CATALOG_CL_DEPENDENCIES = {
    CustomListName.TAGS: set(CATALOG_TAGS),
    CustomListName.QUALITY_ATTRIBUTES: {QUALITY_ATTRIBUTE},
}
EXPORT_USER_1 = "test_user1"
EXPORT_USER_2 = "test_user2"
EXPORT_USER_DEPENDENCIES = {EXPORT_USER_1, EXPORT_USER_2}

EXPORT_MODEL_ID = "testModel"
EXPORT_VERSION_ID = "0.0.1"
EXPORT_EVIDENCE_ID = "evidence.accuracy across gardens"
EXPORT_CARD_ID = "card.default"
EXPORT_SUITE_ID = "suite.default"
ARTIFACT_EXPORT_DATA: dict[str, Any] = {
    EXPORT_MODEL_ID: {
        VERSIONS_KEY: {
            EXPORT_VERSION_ID: {
                EXPORT_EVIDENCE_ID: ArtifactModelFactory.make(
                    ArtifactType.EVIDENCE,
                    EXPORT_EVIDENCE_ID,
                    user=EXPORT_USER_1,
                ).to_json()
            },
        },
        CARDS_KEY: {
            EXPORT_CARD_ID: ArtifactModelFactory.make(
                ArtifactType.NEGOTIATION_CARD,
                EXPORT_CARD_ID,
                user=EXPORT_USER_2,
            ).to_json()
        },
        SUITES_KEY: {
            EXPORT_SUITE_ID: ArtifactModelFactory.make(
                ArtifactType.TEST_SUITE,
                EXPORT_SUITE_ID,
                user=EXPORT_USER_1
            ).to_json()
        }
    }
}
CUSTOM_LIST_EXPORT_DATA: dict[str, Any] = {
    "classification": [
        {
            "name": "test1",
            "description": "test1",
            "parent": None,
        }
    ]
}
USER_EXPORT_DATA: dict[str, Any] = {
    EXPORT_USER_1: build_test_user(username=EXPORT_USER_1, role=RoleType.ADMIN)
    .to_hashed_user()
    .to_json(),
    EXPORT_USER_2: build_test_user(
        username=EXPORT_USER_2, role=RoleType.REGULAR
    )
    .to_hashed_user()
    .to_json(),
}
CATALOG_EXPORT_DATA: dict[str, Any] = {
    "local": [
        {
            "header": {
                "identifier": "example",
                "creator": EXPORT_USER_1,
                "created": -1,
                "updater": None,
                "updated": -1,
                "catalog_id": "local",
            },
            "tags": CATALOG_TAGS,
            "quality_attribute": QUALITY_ATTRIBUTE,
            "code": "blah",
            "description": "Check that log enteries are produced for all OOD inputs",
            "inputs": "The model log path",
            "output": "Model logs; if OOD inputs are logged",
        }
    ]
}
ALL_EXPORT_DATA: dict[str, Any] = {
    MODELS_KEY: ARTIFACT_EXPORT_DATA,
    CUSTOM_LISTS_KEY: CUSTOM_LIST_EXPORT_DATA,
    USERS_KEY: USER_EXPORT_DATA,
    CATALOG_KEY: CATALOG_EXPORT_DATA,
}


def create_all_export_spec(
    artifact_store: ArtifactStore,
    user_store: UserStore,
    catalog_stores: CatalogStoreGroup,
) -> ExportSpec:
    """Create an export spec to export everything."""
    return ExportSpec(
        artifact_store, user_store, catalog_stores, "*", "*", "*", "*"
    )


def write_export_users(
    user_store: UserStore,
    users: Iterable[User] = [],
) -> None:
    """Write test users to provided user store."""
    if not users:
        users = [User(**user) for user in USER_EXPORT_DATA.values()]

    with ManagedUserSession(user_store.session()) as user_store_session:
        for user in users:
            user_store_session.user_mapper.create(user)


@pytest.fixture
def patched_export():
    """Fixture to patch export functions."""

    def _export_artifacts_with_fixtures(
        selected_models: dict[str, set[str]], artifact_store: ArtifactStore
    ):
        return (
            ARTIFACT_EXPORT_DATA,
            ARTIFACT_CL_DEPENDENCIES,
            EXPORT_USER_DEPENDENCIES,
        )

    def _export_custom_lists_with_fixtures(
        full_list_names: set[CustomListName],
        required_entries: dict[CustomListName, set[str]],
        custom_list_store: CustomListStore,
    ):
        return CUSTOM_LIST_EXPORT_DATA

    def _export_users_with_fixtures(
        user_list: set[str], user_deps: set[str], user_store: UserStore
    ):
        return USER_EXPORT_DATA

    def _export_catalogs_with_fixtures(
        selected_catalogs: set[str], catalog_stores: CatalogStoreGroup
    ):
        return (
            CATALOG_EXPORT_DATA,
            CATALOG_CL_DEPENDENCIES,
            EXPORT_USER_DEPENDENCIES,
        )

    with (
        patch(
            "mlte.store.import_export.export_store._export_artifacts",
            side_effect=_export_artifacts_with_fixtures,
        ),
        patch(
            "mlte.store.import_export.export_store._export_custom_lists",
            side_effect=_export_custom_lists_with_fixtures,
        ),
        patch(
            "mlte.store.import_export.export_store._export_users",
            side_effect=_export_users_with_fixtures,
        ),
        patch(
            "mlte.store.import_export.export_store._export_catalogs",
            side_effect=_export_catalogs_with_fixtures,
        ),
    ):
        yield _export
