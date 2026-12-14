from typing import Any

import mlte.store.error as errors
from mlte.artifact.model import ArtifactModel
from mlte.catalog.model import CatalogEntry
from mlte.context.model import Model, Version
from mlte.custom_list.custom_list_names import CustomListName
from mlte.custom_list.model import CustomListEntryModel
from mlte.store.artifact.store import ArtifactStore
from mlte.store.artifact.store_session import ManagedArtifactSession
from mlte.store.catalog.catalog_group import CatalogStoreGroup
from mlte.store.catalog.store_session import ManagedCatalogSession
from mlte.store.custom_list.store import CustomListStore
from mlte.store.custom_list.store_session import ManagedCustomListSession
from mlte.store.import_export.constants import (
    CARDS_KEY,
    CATALOG_KEY,
    CUSTOM_LISTS_KEY,
    MODELS_KEY,
    SUITES_KEY,
    USERS_KEY,
    VERSIONS_KEY,
)
from mlte.store.user.policy import model_policy
from mlte.store.user.store import UserStore
from mlte.store.user.store_session import ManagedUserSession
from mlte.user.model import BasicUser, User


def import_store(
    import_data: dict[str, Any],
    artifact_store: ArtifactStore,
    custom_list_store: CustomListStore,
    user_store: UserStore,
    catalog_stores: CatalogStoreGroup,
    force: bool = False,
) -> None:
    """
    Import MLTE store objects from json dict.

    :param import_data: Dict of all the store data to be imported.
    :param force: Flag to overwrite data currently in the stores.
    """

    custom_list_data = import_data.get(CUSTOM_LISTS_KEY) or {}
    user_data = import_data.get(USERS_KEY) or {}
    if not force:
        _store_check(import_data, artifact_store, user_store, catalog_stores)

    if custom_list_data:
        _custom_list_check(custom_list_data, custom_list_store, force)

    if custom_list_data:
        _import_custom_lists(custom_list_data, custom_list_store, force)
    if MODELS_KEY in import_data and import_data[MODELS_KEY] is not None:
        _import_artifacts(
            import_data[MODELS_KEY], artifact_store, user_store, force
        )
    if user_data:
        _import_users(user_data, user_store, force)
    if CATALOG_KEY in import_data and import_data[CATALOG_KEY] is not None:
        _import_catalogs(import_data[CATALOG_KEY], catalog_stores, force)


def _store_check(
    import_data: dict[str, Any],
    artifact_store: ArtifactStore,
    user_store: UserStore,
    catalog_stores: CatalogStoreGroup,
) -> None:
    """Check for model and catalog conflicts before importing."""
    if import_data.get(MODELS_KEY):
        _artifact_check(import_data[MODELS_KEY], artifact_store)
    if USERS_KEY in import_data:
        _users_check(import_data[USERS_KEY], user_store)
    if import_data.get(CATALOG_KEY):
        _catalogs_check(import_data[CATALOG_KEY], catalog_stores)


def _artifact_check(
    artifact_data: dict[str, Any],
    artifact_store: ArtifactStore,
) -> None:
    """Check if any models to be imported are already in the store."""
    with ManagedArtifactSession(
        artifact_store.session()
    ) as artifact_store_session:
        model_id_list = artifact_store_session.model_mapper.list_all()
        for model_id in artifact_data.keys():
            if model_id in model_id_list:
                raise errors.ErrorAlreadyExists(f"Model {model_id}")


def _custom_list_check(
    custom_list_data: dict[str, Any],
    custom_list_store: CustomListStore,
    force: bool,
) -> None:
    """Check custom list conflicts and quality attribute parents before writing."""
    qa_categories = CustomListName("qa_categories")
    quality_attributes = CustomListName("quality_attributes")

    with ManagedCustomListSession(custom_list_store.session()) as session:
        mapper = session.custom_list_entry_mapper
        for list_name, entries in custom_list_data.items():
            try:
                custom_list_name = CustomListName(list_name)
            except ValueError as exc:
                raise errors.ErrorNotFound(
                    f"CustomListName {list_name} does not exist."
                ) from exc

            if force:
                continue

            existing_entries = {
                entry.name: entry.to_json()
                for entry in mapper.list_details(custom_list_name)
            }
            for entry in entries:
                name = entry["name"]
                if name not in existing_entries:
                    continue
                incoming = CustomListEntryModel(**entry).to_json()
                if incoming != existing_entries[name]:
                    raise errors.ErrorAlreadyExists(
                        f"Entry {name} in Custom List {list_name}"
                    )

        attributes_with_parents = {
            entry["name"]: entry["parent"]
            for entry in custom_list_data.get(quality_attributes, [])
            if entry.get("parent")
        }
        if attributes_with_parents:
            available_categories = set(mapper.list_all(qa_categories))
            available_categories.update(
                entry["name"]
                for entry in custom_list_data.get(qa_categories, [])
            )
            for attribute, parent in attributes_with_parents.items():
                if parent not in available_categories:
                    raise errors.ErrorNotFound(
                        f"QA category {parent} for quality attribute {attribute}"
                    )


def _users_check(user_data: dict[str, Any], user_store: UserStore) -> None:
    """Check if any users to be imported are already in the store."""
    with ManagedUserSession(user_store.session()) as user_store_session:
        user_name_list = user_store_session.user_mapper.list_all()
        for user_name in user_data.keys():
            if user_name in user_name_list:
                raise errors.ErrorAlreadyExists(f"User {user_name}")


def _catalogs_check(
    catalogs_data: dict[str, Any],
    catalog_stores: CatalogStoreGroup,
) -> None:
    """Check if any catalog entries to be imported are already in the store."""
    for catalog_name in catalogs_data.keys():
        with ManagedCatalogSession(
            catalog_stores.catalogs[catalog_name].session()
        ) as catalog_store_session:
            entry_list = catalog_store_session.entry_mapper.list_all()
            for entry in catalogs_data[catalog_name]:
                entry_id = entry["header"]["identifier"]
                if entry_id in entry_list:
                    raise errors.ErrorAlreadyExists(
                        f"Entry {entry_id} in catalog {catalog_name}"
                    )


def _import_artifacts(
    artifact_data: dict[str, Any],
    artifact_store: ArtifactStore,
    user_store: UserStore,
    force: bool = False,
) -> None:
    """Import artifact data into store."""
    with ManagedArtifactSession(
        artifact_store.session()
    ) as artifact_store_session:
        model_id_list = artifact_store_session.model_mapper.list_all()
        artifact_mapper = artifact_store_session.artifact_mapper
        version_mapper = artifact_store_session.version_mapper

        for model_id, model_data in artifact_data.items():
            if model_id not in model_id_list:
                artifact_store_session.model_mapper.create(
                    Model(identifier=model_id)
                )

                with ManagedUserSession(
                    user_store.session()
                ) as user_store_session:
                    admin_user = user_store_session.user_mapper.read("admin")

                    _ = model_policy.create_model_policy(
                        model_id, admin_user, user_store_session.policy_store
                    )

            existing_versions = set(version_mapper.list_all(model_id))

            for version_id, artifacts in model_data[VERSIONS_KEY].items():
                if version_id not in existing_versions:
                    version_mapper.create(
                        Version(identifier=version_id), model_id
                    )
                    existing_versions.add(version_id)

                scope = (model_id, version_id)
                existing_artifact_ids = set(artifact_mapper.list_all(scope))

                for artifact_id, artifact in artifacts.items():
                    artifact_model = ArtifactModel(**artifact)
                    if artifact_id not in existing_artifact_ids:
                        artifact_mapper.write_artifact_with_header(
                            model_id,
                            version_id,
                            artifact_model,
                            user=artifact_model.header.creator,
                        )
                    elif force:
                        artifact_mapper.edit(artifact_model, scope)

            version_id = list(model_data[VERSIONS_KEY].keys())[0]
            scope = (model_id, version_id)
            for key in (CARDS_KEY, SUITES_KEY):
                artifacts = model_data.get(key, {})
                if not artifacts:
                    continue

                for artifact_id, artifact in model_data[key].items():
                    artifact = ArtifactModel(**artifact)
                    if artifact_id not in artifact_mapper.list_all(scope):
                        artifact_mapper.write_artifact_with_header(
                            model_id,
                            version_id,
                            artifact,
                            user=artifact.header.creator,
                        )
                    elif force:
                        artifact_mapper.edit((artifact), scope)



def _import_custom_lists(
    custom_list_data: dict[str, Any],
    custom_list_store: CustomListStore,
    force: bool = False,
) -> None:
    """Import custom list entries, creating QA categories before attributes."""
    qa_categories = CustomListName("qa_categories")
    list_names = sorted(
        custom_list_data, key=lambda name: name != qa_categories
    )

    with ManagedCustomListSession(
        custom_list_store.session()
    ) as custom_list_store_session:
        mapper = custom_list_store_session.custom_list_entry_mapper
        for list_name in list_names:
            custom_list_name = CustomListName(list_name)
            existing_names = set(mapper.list_all(custom_list_name))
            for entry in custom_list_data[list_name]:
                name = entry["name"]
                if name not in existing_names:
                    mapper.create(
                        CustomListEntryModel(**entry), custom_list_name
                    )
                    existing_names.add(name)
                elif force:
                    mapper.edit(CustomListEntryModel(**entry), custom_list_name)


def _import_users(
    user_data: dict[str, Any],
    user_store: UserStore,
    force: bool = False,
) -> None:
    """Import users with groups and permissions present in the destination."""
    with ManagedUserSession(user_store.session()) as session:
        user_mapper = session.user_mapper
        existing_users = set(user_mapper.list_all())
        existing_groups = set(session.group_mapper.list_all())
        existing_permissions = set(session.permission_mapper.list_all())

        for user_name, user in user_data.items():
            user_exists = user_name in existing_users
            if user_exists and not force:
                continue

            user = BasicUser(**user) if user_exists else User(**user)
            user.groups = [
                group for group in user.groups if group.name in existing_groups
            ]

            # NOTE : This allows a user to maintain permissions to a resource with the same name as they had in their
            #   previous system.
            for group in user.groups:
                group.permissions = [
                    permission
                    for permission in group.permissions
                    if permission.to_str() in existing_permissions
                ]

            if isinstance(user, User):
                user_mapper.create(user)
            else:
                user_mapper.edit(user)


def _import_catalogs(
    catalogs_data: dict[str, Any],
    catalog_stores: CatalogStoreGroup,
    force: bool = False,
) -> None:
    """Import catalog data into store."""
    for catalog_name in catalogs_data.keys():
        with ManagedCatalogSession(
            catalog_stores.catalogs[catalog_name].session()
        ) as catalog_store_session:
            entry_list = catalog_store_session.entry_mapper.list_all()

            for entry in catalogs_data[catalog_name]:
                entry_id = entry["header"]["identifier"]
                if entry_id not in entry_list:
                    catalog_store_session.entry_mapper.create(
                        CatalogEntry(**entry)
                    )
                elif entry_id in entry_list and force:
                    catalog_store_session.entry_mapper.edit(
                        CatalogEntry(**entry)
                    )
