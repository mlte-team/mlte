"""Unit tests for export."""

import json
import typing
import zipfile
from pathlib import Path

import pytest

from mlte.artifact.model import ArtifactModel
from mlte.catalog.model import CatalogEntry
from mlte.context.model import Model, Version
from mlte.custom_list.custom_list_names import CustomListName
from mlte.store.artifact.store_session import ManagedArtifactSession
from mlte.store.base import StoreType
from mlte.store.catalog.store_session import ManagedCatalogSession
from mlte.store.constants import LOCAL_CATALOG_STORE_ID, SAMPLE_CATALOG_STORE_ID
from mlte.store.import_export.constants import (
    CARDS_KEY,
    CATALOG_KEY,
    CUSTOM_LISTS_KEY,
    EXPORT_JSON_FILE,
    EXPORT_ZIP_FILE,
    MODELS_KEY,
    SUITES_KEY,
    USERS_KEY,
    VERSIONS_KEY,
)
from mlte.store.import_export.export_store import (
    ExportSpec,
    _export,
    _export_artifacts,
    _export_catalogs,
    _export_custom_lists,
    _export_users,
    export_to_file,
)
from mlte.store.unified_store import UnifiedStore
from mlte.store.user.policy import user_policy
from mlte.store.user.store_session import ManagedUserSession
from mlte.user.model import User, UserWithPassword
from test.backend.fixture.user_generator import (
    build_test_user,
    setup_test_group,
)
from test.store.conftest import create_test_unified_store
from test.store.import_export.conftest import (
    ARTIFACT_CL_DEPENDENCIES,
    ARTIFACT_EXPORT_DATA,
    CATALOG_CL_DEPENDENCIES,
    CATALOG_EXPORT_DATA,
    CUSTOM_LIST_EXPORT_DATA,
    EXPORT_CARD_ID,
    EXPORT_EVIDENCE_ID,
    EXPORT_MODEL_ID,
    EXPORT_SUITE_ID,
    EXPORT_USER_1,
    EXPORT_USER_2,
    EXPORT_USER_DEPENDENCIES,
    EXPORT_VERSION_ID,
    USER_EXPORT_DATA,
    create_all_export_spec,
    write_export_users,
)
from test.store.user.test_underlying import (
    get_internal_store_session,
)
from test.store.utils import store_types


@pytest.mark.parametrize("store_type", list(store_types()))
def test_export_to_file(
    store_type: StoreType, tmp_path: Path, patched_setup_stores, patched_export
) -> None:
    """Tests that export is written to file."""
    stores: UnifiedStore = create_test_unified_store(
        store_type, tmp_path, patched_setup_stores
    )
    output_dir = tmp_path / "export"
    zip_path = output_dir / EXPORT_ZIP_FILE
    all_export_spec = create_all_export_spec(
        stores.artifact_store, stores.user_store, stores.catalog_stores
    )
    export_to_file(
        all_export_spec,
        stores.artifact_store,
        stores.custom_list_store,
        stores.user_store,
        stores.catalog_stores,
        output_dir,
    )

    assert output_dir.exists()
    assert zip_path.exists()

    with zipfile.ZipFile(zip_path, "r") as zip_ref:
        assert EXPORT_JSON_FILE in zip_ref.namelist()

        with zip_ref.open(EXPORT_JSON_FILE) as json_file:
            export_json = json.load(json_file)

            assert export_json[MODELS_KEY] == ARTIFACT_EXPORT_DATA
            assert export_json[CUSTOM_LISTS_KEY] == CUSTOM_LIST_EXPORT_DATA
            assert export_json[USERS_KEY] == USER_EXPORT_DATA
            assert export_json[CATALOG_KEY] == CATALOG_EXPORT_DATA


@pytest.mark.parametrize("store_type", list(store_types()))
def test_export(
    store_type: StoreType,
    tmp_path: Path,
    patched_setup_stores,
    patched_export,
) -> None:
    """Tests that all exports happen together properly."""
    stores: UnifiedStore = create_test_unified_store(
        store_type, tmp_path, patched_setup_stores
    )

    all_export_spec = create_all_export_spec(
        stores.artifact_store, stores.user_store, stores.catalog_stores
    )
    export = _export(
        all_export_spec,
        stores.artifact_store,
        stores.custom_list_store,
        stores.user_store,
        stores.catalog_stores,
    )

    assert export[MODELS_KEY] == ARTIFACT_EXPORT_DATA
    assert export[CUSTOM_LISTS_KEY] == CUSTOM_LIST_EXPORT_DATA
    assert export[USERS_KEY] == USER_EXPORT_DATA
    assert export[CATALOG_KEY] == CATALOG_EXPORT_DATA


@pytest.mark.parametrize("store_type", list(store_types()))
def test_export_artifacts(
    store_type: StoreType,
    tmp_path: Path,
    patched_setup_stores,
) -> None:
    """Tests that artifacts can be exported."""
    stores: UnifiedStore = create_test_unified_store(
        store_type, tmp_path, patched_setup_stores
    )

    card = ARTIFACT_EXPORT_DATA[EXPORT_MODEL_ID][CARDS_KEY][EXPORT_CARD_ID]
    suite = ARTIFACT_EXPORT_DATA[EXPORT_MODEL_ID][SUITES_KEY][EXPORT_SUITE_ID]
    evidence = ARTIFACT_EXPORT_DATA[EXPORT_MODEL_ID][VERSIONS_KEY][
        EXPORT_VERSION_ID
    ][EXPORT_EVIDENCE_ID]
    write_export_users(stores.user_store)

    with ManagedArtifactSession(
        stores.artifact_store.session()
    ) as artifact_store_session:
        artifact_store_session.model_mapper.create(
            Model(identifier=EXPORT_MODEL_ID)
        )
        artifact_store_session.version_mapper.create(
            Version(identifier=EXPORT_VERSION_ID), EXPORT_MODEL_ID
        )
        written_card = (
            artifact_store_session.artifact_mapper.write_artifact_with_header(
                EXPORT_MODEL_ID,
                EXPORT_VERSION_ID,
                ArtifactModel(**card),
                user=EXPORT_USER_1,
            )
        )
        written_suite = (
            artifact_store_session.artifact_mapper.write_artifact_with_header(
                EXPORT_MODEL_ID,
                EXPORT_VERSION_ID,
                ArtifactModel(**suite),
                user=EXPORT_USER_1,
            )
        )
        written_evidence = (
            artifact_store_session.artifact_mapper.write_artifact_with_header(
                EXPORT_MODEL_ID,
                EXPORT_VERSION_ID,
                ArtifactModel(**evidence),
                user=EXPORT_USER_2,
            )
        )

    all_export_spec = create_all_export_spec(
        stores.artifact_store, stores.user_store, stores.catalog_stores
    )
    all_export, all_cl_deps, all_user_deps = _export_artifacts(
        all_export_spec.models, stores.artifact_store
    )
    assert (
        all_export[EXPORT_MODEL_ID][CARDS_KEY][written_card.header.identifier]
        == written_card.to_json()
    )
    assert (
        all_export[EXPORT_MODEL_ID][SUITES_KEY][written_suite.header.identifier]
        == written_suite.to_json()
    )
    assert all_export[EXPORT_MODEL_ID][VERSIONS_KEY] == {
        EXPORT_VERSION_ID: {
            written_evidence.header.identifier: written_evidence.to_json()
        }
    }
    for list_name, names in ARTIFACT_CL_DEPENDENCIES.items():
        assert names <= all_cl_deps[list_name]
    for user in all_user_deps:
        assert user in EXPORT_USER_DEPENDENCIES

    partial_spec = ExportSpec(
        stores.artifact_store,
        stores.user_store,
        stores.catalog_stores,
        {EXPORT_MODEL_ID: {EXPORT_VERSION_ID}},
        "*",
        "*",
        "*",
    )
    partial_export, _, _ = _export_artifacts(
        partial_spec.models, stores.artifact_store
    )
    assert (
        written_card.header.identifier
        in partial_export[EXPORT_MODEL_ID][CARDS_KEY]
    )
    assert (
        partial_export[EXPORT_MODEL_ID][CARDS_KEY][
            written_card.header.identifier
        ]
        == written_card.to_json()
    )
    assert partial_export[EXPORT_MODEL_ID][VERSIONS_KEY] == {
        EXPORT_VERSION_ID: {
            written_evidence.header.identifier: written_evidence.to_json()
        }
    }

    none_spec = ExportSpec(
        stores.artifact_store,
        stores.user_store,
        stores.catalog_stores,
    )
    none_export, _, _ = _export_artifacts(
        none_spec.models, stores.artifact_store
    )
    assert none_export == {}


@pytest.mark.parametrize("store_type", list(store_types()))
def test_export_custom_lists(
    store_type: StoreType,
    tmp_path: Path,
    patched_setup_stores,
) -> None:
    """Test that custom lists can be exported."""
    stores: UnifiedStore = create_test_unified_store(
        store_type, tmp_path, patched_setup_stores
    )

    all_export_spec = create_all_export_spec(
        stores.artifact_store, stores.user_store, stores.catalog_stores
    )
    all_export = _export_custom_lists(
        all_export_spec.custom_lists, {}, stores.custom_list_store
    )
    for name in CustomListName:
        assert name in all_export

    partial_spec = ExportSpec(
        stores.artifact_store,
        stores.user_store,
        stores.catalog_stores,
        {},
        {CustomListName.QUALITY_ATTRIBUTES},
        set(),
        set(),
    )
    partial_export = _export_custom_lists(
        partial_spec.custom_lists, {}, stores.custom_list_store
    )
    assert CustomListName.QUALITY_ATTRIBUTES in partial_export
    assert CustomListName.QA_CATEGORIES in partial_export
    assert CustomListName.TAGS not in partial_export

    none_spec = ExportSpec(
        stores.artifact_store,
        stores.user_store,
        stores.catalog_stores,
    )
    none_export = _export_custom_lists(
        none_spec.custom_lists, {}, stores.custom_list_store
    )
    assert none_export == {}


@pytest.mark.parametrize("store_type", list(store_types()))
def test_export_users(
    store_type: StoreType,
    tmp_path: Path,
    patched_setup_stores,
) -> None:
    """Tests that users can be exported."""
    stores: UnifiedStore = create_test_unified_store(
        store_type, tmp_path, patched_setup_stores
    )
    test_user = build_test_user()
    write_export_users(stores.user_store)

    with ManagedUserSession(stores.user_store.session()) as user_store_session:
        internal_store = get_internal_store_session(
            user_store_session, store_type
        )
        test_user = typing.cast(
            UserWithPassword,
            user_policy.set_default_user_policies(
                test_user, internal_store.policy_store
            ),
        )
        setup_test_group(user_store_session)
        user_store_session.user_mapper.create(test_user)

    all_export_spec = create_all_export_spec(
        stores.artifact_store,
        stores.user_store,
        stores.catalog_stores,
    )
    all_export = _export_users(
        all_export_spec.users, EXPORT_USER_DEPENDENCIES, stores.user_store
    )
    assert test_user.username in all_export
    assert test_user == User(**all_export[test_user.username])

    partial_spec = ExportSpec(
        stores.artifact_store,
        stores.user_store,
        stores.catalog_stores,
        {},
        set(),
        {test_user.username},
        set(),
    )
    partial_export = _export_users(partial_spec.users, set(), stores.user_store)
    assert test_user.username in partial_export
    assert test_user == User(**partial_export[test_user.username])

    none_spec = ExportSpec(
        stores.artifact_store,
        stores.user_store,
        stores.catalog_stores,
    )
    none_export = _export_users(none_spec.users, set(), stores.user_store)
    assert none_export == {}


@pytest.mark.parametrize("store_type", list(store_types()))
def test_export_catalogs(
    store_type: StoreType, tmp_path: Path, patched_setup_stores
) -> None:
    """Tests that local catalog can be exported."""
    stores: UnifiedStore = create_test_unified_store(
        store_type, tmp_path, patched_setup_stores
    )
    entry = CatalogEntry(**CATALOG_EXPORT_DATA[LOCAL_CATALOG_STORE_ID][0])
    local_catalog = stores.catalog_stores.catalogs[LOCAL_CATALOG_STORE_ID]
    write_export_users(stores.user_store)
    with ManagedCatalogSession(local_catalog.session()) as session:
        session.entry_mapper.create(entry)

    all_export_spec = create_all_export_spec(
        stores.artifact_store, stores.user_store, stores.catalog_stores
    )
    all_export, all_cl_deps, all_user_deps = _export_catalogs(
        all_export_spec.catalogs, stores.catalog_stores
    )
    assert SAMPLE_CATALOG_STORE_ID in all_export
    assert LOCAL_CATALOG_STORE_ID in all_export
    assert entry.header.identifier in {
        item["header"]["identifier"]
        for item in all_export[LOCAL_CATALOG_STORE_ID]
    }
    for list_name, names in CATALOG_CL_DEPENDENCIES.items():
        assert names <= all_cl_deps[list_name]
    assert entry.header.creator in all_user_deps

    partial_spec = ExportSpec(
        stores.artifact_store,
        stores.user_store,
        stores.catalog_stores,
        {},
        set(),
        set(),
        {LOCAL_CATALOG_STORE_ID},
    )
    partial_export, _, _ = _export_catalogs(
        partial_spec.catalogs, stores.catalog_stores
    )
    assert SAMPLE_CATALOG_STORE_ID not in partial_export
    assert LOCAL_CATALOG_STORE_ID in partial_export

    none_spec = ExportSpec(
        stores.artifact_store,
        stores.user_store,
        stores.catalog_stores,
    )
    none_export, _, _ = _export_catalogs(
        none_spec.catalogs, stores.catalog_stores
    )
    assert none_export == {}
