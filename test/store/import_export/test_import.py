from pathlib import Path

import pytest

from mlte.artifact.model import ArtifactModel
import mlte.store.error as errors
from mlte.artifact.type import ArtifactType
from mlte.catalog.model import CatalogEntry
from mlte.custom_list.custom_list_names import CustomListName
from mlte.custom_list.model import CustomListEntryModel
from mlte.store.artifact.store_session import ManagedArtifactSession
from mlte.store.base import StoreType
from mlte.store.catalog.store_session import ManagedCatalogSession
from mlte.store.custom_list.store_session import ManagedCustomListSession
from mlte.store.import_export.constants import (
    CARDS_KEY,
    MODELS_KEY,
    SUITES_KEY,
    VERSIONS_KEY,
)
from mlte.store.import_export.import_store import (
    _import_catalogs,
    _import_custom_lists,
    _import_users,
    import_store,
)
from mlte.store.unified_store import UnifiedStore
from mlte.store.user.store_session import ManagedUserSession
from mlte.user.model import User
from test.fixture.artifact import ArtifactModelFactory
from test.store.conftest import create_test_unified_store
from test.store.import_export.conftest import (
    ALL_EXPORT_DATA,
    ARTIFACT_EXPORT_DATA,
    CATALOG_EXPORT_DATA,
    CUSTOM_LIST_EXPORT_DATA,
    EXPORT_CARD_ID,
    EXPORT_EVIDENCE_ID,
    EXPORT_MODEL_ID,
    EXPORT_SUITE_ID,
    EXPORT_VERSION_ID,
    USER_EXPORT_DATA,
    write_export_users,
)
from test.store.utils import store_types


@pytest.mark.parametrize("store_type", list(store_types()))
def test_import(
    store_type: StoreType,
    tmp_path: Path,
    patched_setup_stores,
) -> None:
    """Tests that all import happen together properly."""
    stores: UnifiedStore = create_test_unified_store(
        store_type, tmp_path, patched_setup_stores
    )

    import_store(
        ALL_EXPORT_DATA,
        stores.artifact_store,
        stores.custom_list_store,
        stores.user_store,
        stores.catalog_stores,
    )

    with pytest.raises(errors.ErrorAlreadyExists):
        import_store(
            ALL_EXPORT_DATA,
            stores.artifact_store,
            stores.custom_list_store,
            stores.user_store,
            stores.catalog_stores,
        )

    import_store(
        ALL_EXPORT_DATA,
        stores.artifact_store,
        stores.custom_list_store,
        stores.user_store,
        stores.catalog_stores,
        True,
    )


@pytest.mark.parametrize("store_type", list(store_types()))
def test_import_artifacts(
    store_type: StoreType,
    tmp_path: Path,
    patched_setup_stores,
) -> None:
    """Tests that artifacts can be imported."""
    stores: UnifiedStore = create_test_unified_store(
        store_type, tmp_path, patched_setup_stores
    )

    EXPORT_MODEL_ID
    EXPORT_VERSION_ID
    card = ARTIFACT_EXPORT_DATA[EXPORT_MODEL_ID][CARDS_KEY][EXPORT_CARD_ID]
    suite = ARTIFACT_EXPORT_DATA[EXPORT_MODEL_ID][SUITES_KEY][EXPORT_SUITE_ID]
    evidence = ARTIFACT_EXPORT_DATA[EXPORT_MODEL_ID][VERSIONS_KEY][EXPORT_VERSION_ID][EXPORT_EVIDENCE_ID]
    import_data = {
        MODELS_KEY: {
            EXPORT_MODEL_ID: {
                VERSIONS_KEY: {
                    EXPORT_VERSION_ID: {evidence["header"]["identifier"]: evidence}
                },
                CARDS_KEY: {card["header"]["identifier"]: card},
                SUITES_KEY: {suite["header"]["identifier"]: suite},
            }
        }
    }

    import_store(
        import_data,
        stores.artifact_store,
        stores.custom_list_store,
        stores.user_store,
        stores.catalog_stores,
    )

    with ManagedArtifactSession(
        stores.artifact_store.session()
    ) as artifact_store_session:
        read_card = artifact_store_session.artifact_mapper.read(
            card["header"]["identifier"], (EXPORT_MODEL_ID, EXPORT_VERSION_ID)
        )
        read_card.header.timestamp = -1
        assert ArtifactModel(**card) == read_card

        read_suite = artifact_store_session.artifact_mapper.read(
            suite["header"]["identifier"], (EXPORT_MODEL_ID, EXPORT_VERSION_ID)
        )
        read_suite.header.timestamp = -1
        assert ArtifactModel(**suite) == read_suite

        read_evidence = artifact_store_session.artifact_mapper.read(
            evidence["header"]["identifier"], (EXPORT_MODEL_ID, EXPORT_VERSION_ID)
        )
        read_evidence.header.timestamp = -1
        assert ArtifactModel(**evidence) == read_evidence


@pytest.mark.parametrize("store_type", list(store_types()))
def test_import_custom_lists(
    store_type: StoreType,
    tmp_path: Path,
    patched_setup_stores,
) -> None:
    """Test that custom lists can be imported."""
    stores: UnifiedStore = create_test_unified_store(
        store_type, tmp_path, patched_setup_stores
    )
    _import_custom_lists(CUSTOM_LIST_EXPORT_DATA, stores.custom_list_store)

    with ManagedCustomListSession(
        stores.custom_list_store.session()
    ) as custom_list_store_session:
        mapper = custom_list_store_session.custom_list_entry_mapper
        for list_name, entries in CUSTOM_LIST_EXPORT_DATA.items():
            for entry in entries:
                assert CustomListEntryModel(**entry) == mapper.read(
                    entry["name"], CustomListName(list_name)
                )


@pytest.mark.parametrize("store_type", list(store_types()))
def test_import_users(
    store_type: StoreType,
    tmp_path: Path,
    patched_setup_stores,
) -> None:
    """Test that users can be imported."""
    stores: UnifiedStore = create_test_unified_store(
        store_type, tmp_path, patched_setup_stores
    )
    username = list(USER_EXPORT_DATA)[0]
    user = USER_EXPORT_DATA[username]

    _import_users(
        {
            username: {
                **user,
                "groups": [{"name": "missing-import-group", "permissions": []}],
            }
        },
        stores.user_store,
    )

    with ManagedUserSession(stores.user_store.session()) as user_store_session:
        imported_user = user_store_session.user_mapper.read(username)
        assert User(**user) == imported_user
        assert "missing-import-group" not in {
            group.name for group in imported_user.groups
        }


@pytest.mark.parametrize("store_type", list(store_types()))
def test_import_catalogs(
    store_type: StoreType,
    tmp_path: Path,
    patched_setup_stores,
) -> None:
    """Test that catalogs can be imported."""
    stores: UnifiedStore = create_test_unified_store(
        store_type, tmp_path, patched_setup_stores
    )
    catalog_name = list(CATALOG_EXPORT_DATA)[0]
    entry = CATALOG_EXPORT_DATA[catalog_name][0]
    write_export_users(stores.user_store)

    _import_catalogs(CATALOG_EXPORT_DATA, stores.catalog_stores)

    with ManagedCatalogSession(
        stores.catalog_stores.catalogs[catalog_name].session()
    ) as catalog_store_session:
        assert CatalogEntry(**entry) == catalog_store_session.entry_mapper.read(
            entry["header"]["identifier"]
        )
