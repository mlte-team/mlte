"""Base store export class."""

import json
import tempfile
import zipfile
from pathlib import Path
from typing import Any, Final, Literal

from mlte.artifact.type import ArtifactType
from mlte.custom_list.custom_list_names import (
    CustomListName,
    CustomListParentMappings,
)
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
    EXPORT_JSON_FILE,
    EXPORT_ZIP_FILE,
    MODELS_KEY,
    SUITES_KEY,
    USERS_KEY,
    VERSIONS_KEY,
)
from mlte.store.user.store import UserStore
from mlte.store.user.store_session import ManagedUserSession

# Used to specify all for exports. Final is used for comparison with the inputs to see if they are the wildcard.
# The literal is used to annote types. They are both needed as using one for the others purpose causes typecheck
# or comparison errors.
EXPORT_WILDCARD: Final = "*"
ExportWildcard = Literal["*"]


class ExportSpec:
    """Specification of MLTE store objects to be exported."""

    models: dict[str, set[str]]
    """Dict of models to be exported. Key is model ID, value is list of versions."""

    custom_lists: set[CustomListName]
    """List of custom lists to be exported."""

    users: set[str]
    """List of user IDs for users to be exported."""

    catalogs: set[str]
    """List of catalogs to be exported."""

    def __init__(
        self,
        artifact_store: ArtifactStore,
        user_store: UserStore,
        catalog_stores: CatalogStoreGroup,
        models: dict[str, set[str] | ExportWildcard]
        | ExportWildcard
        | None = None,
        custom_lists: set[CustomListName] | ExportWildcard | None = None,
        users: set[str] | ExportWildcard | None = None,
        catalogs: set[str] | ExportWildcard | None = None,
    ) -> None:
        self.models = self._setup_artifacts(artifact_store, models)
        self.custom_lists = self._setup_custom_lists(custom_lists)
        self.users = self._setup_users(user_store, users)
        self.catalogs = self._setup_catalogs(catalog_stores, catalogs)

    def _setup_artifacts(
        self,
        artifact_store: ArtifactStore,
        models: dict[str, set[str] | ExportWildcard] | ExportWildcard | None,
    ) -> dict[str, set[str]]:
        """Setup artifact export, accounts for the all option."""
        resolved_models: dict[str, set[str]] = {}

        if models is None:
            return resolved_models

        with ManagedArtifactSession(artifact_store.session()) as session:
            target_models: dict[str, set[str] | ExportWildcard]
            if models == EXPORT_WILDCARD:
                target_models = {
                    model_id: EXPORT_WILDCARD
                    for model_id in session.model_mapper.list_all()
                }
            else:
                target_models = models

            for model_id, versions in target_models.items():
                if versions == EXPORT_WILDCARD:
                    resolved_models[model_id] = set(
                        session.version_mapper.list_all(model_id)
                    )
                elif versions:
                    resolved_models[model_id] = versions

        return resolved_models

    def _setup_custom_lists(
        self, custom_lists: set[CustomListName] | ExportWildcard | None
    ) -> set[CustomListName]:
        """Setup custom list export, accounts for the all option."""
        if custom_lists is None:
            return set()
        elif custom_lists == EXPORT_WILDCARD:
            return set(CustomListName)
        return custom_lists

    def _setup_users(
        self, user_store: UserStore, users: set[str] | ExportWildcard | None
    ) -> set[str]:
        """Setup user export, accounts for the all option."""
        if users is None:
            return set()
        elif users == EXPORT_WILDCARD:
            with ManagedUserSession(user_store.session()) as session:
                return set(session.user_mapper.list_all())
        return users

    def _setup_catalogs(
        self,
        catalog_stores: CatalogStoreGroup,
        catalogs: set[str] | ExportWildcard | None,
    ) -> set[str]:
        """Setup catalog export, accounts for the all option."""
        if catalogs is None:
            return set()
        elif catalogs == EXPORT_WILDCARD:
            return set(catalog_stores.catalogs.keys())
        return catalogs


def export_to_file(
    export_spec: ExportSpec,
    artifact_store: ArtifactStore,
    custom_list_store: CustomListStore,
    user_store: UserStore,
    catalog_stores: CatalogStoreGroup,
    output_path: Path | None = None,
) -> Path:
    """
    Export store data, writes the exported JSON to output_path as zip file.

    :param export_spec: Selection of MLTE store objects to be exported
    :param output_path: Directory or file path to write zipped JSON to
    :returns: Path of the exported zip file
    """
    export_json = _export(
        export_spec,
        artifact_store,
        custom_list_store,
        user_store,
        catalog_stores,
    )

    if output_path is None:
        target_dir = Path(tempfile.mkdtemp())
        zip_file_path = target_dir / EXPORT_ZIP_FILE
    else:
        if output_path.is_dir() or not output_path.suffix:
            output_path.mkdir(parents=True, exist_ok=True)
            zip_file_path = output_path / EXPORT_ZIP_FILE
        else:
            output_path.parent.mkdir(parents=True, exist_ok=True)
            zip_file_path = output_path

    with zipfile.ZipFile(
        zip_file_path, "w", zipfile.ZIP_DEFLATED
    ) as zip_export_file:
        zip_export_file.writestr(
            EXPORT_JSON_FILE, json.dumps(export_json, indent=2)
        )

    return zip_file_path


def _export(
    export_spec: ExportSpec,
    artifact_store: ArtifactStore,
    custom_list_store: CustomListStore,
    user_store: UserStore,
    catalog_stores: CatalogStoreGroup,
) -> dict[str, Any]:
    """
    Export MLTE store objects as json dict.

    :param export_spec: Selection of MLTE store objects to be exported
    :returns JSON containing all MLTE store objects specified in export_spec:
    """
    # Define object to hold all JSON output
    export_dict: dict[str, Any] = {
        MODELS_KEY: {},
        CUSTOM_LISTS_KEY: {},
        USERS_KEY: {},
        CATALOG_KEY: {},
    }

    # Read items to be exported and handle dependencies
    cl_deps: dict[CustomListName, set[str]] = {}
    user_deps: set[str] = set()

    # Artifacts have custom list (problem_type, classification, quality_attributes) and user depndencies, so grab and updates sets
    artifact_export, artifact_cl_deps, artifact_user_deps = _export_artifacts(
        export_spec.models, artifact_store
    )
    export_dict[MODELS_KEY] = artifact_export
    _add_all_cl_dependencies(cl_deps, artifact_cl_deps)
    user_deps = user_deps | artifact_user_deps

    # Catlog entries have custom list (quality_attributes) and user depndencies, so grab and updates sets
    catalog_export, catalog_cl_deps, catalog_user_deps = _export_catalogs(
        export_spec.catalogs, catalog_stores
    )
    export_dict[CATALOG_KEY] = catalog_export
    _add_all_cl_dependencies(cl_deps, catalog_cl_deps)
    user_deps = user_deps | catalog_user_deps

    # Custom lists have no dependencies, but they need to export the spec and artifact + catlog deps
    export_dict[CUSTOM_LISTS_KEY] = _export_custom_lists(
        export_spec.custom_lists, cl_deps, custom_list_store
    )
    # Users have no dependencies, but they need to export the spec and artifact + catalog deps
    export_dict[USERS_KEY] = _export_users(
        export_spec.users, user_deps, user_store
    )

    return export_dict


def _export_artifacts(
    selected_models: dict[str, set[str]], artifact_store: ArtifactStore
) -> tuple[dict[str, Any], dict[CustomListName, set[str]], set[str]]:
    """Export selected artifacts and collect their custom-list references."""
    output: dict[str, Any] = {}
    cl_deps: dict[CustomListName, set[str]] = {}
    user_deps: set[str] = set()

    with ManagedArtifactSession(artifact_store.session()) as session:
        for model_id, version_ids in selected_models.items():
            versions: dict[str, dict[str, Any]] = {}
            cards: dict[str, Any] = {}
            suites: dict[str, Any] = {}
            output[model_id] = {
                VERSIONS_KEY: versions,
                CARDS_KEY: cards,
                SUITES_KEY: suites,
            }

            for version_id in version_ids:
                scope = (model_id, version_id)
                version_artifacts: dict[str, Any] = {}
                versions[version_id] = version_artifacts

                for artifact_id in session.artifact_mapper.list_all(scope):
                    artifact = session.artifact_mapper.read(artifact_id, scope)
                    if artifact.header.creator:
                        user_deps.add(str(artifact.header.creator))

                    # Negotiation cards have custom list dependencies, so they must be handled separately.
                    # All model cards will be returned in each version, so cards list is tracked to not process them repeatedly
                    if (
                        artifact.body.artifact_type
                        == ArtifactType.NEGOTIATION_CARD
                        and artifact_id not in cards
                    ):
                        cards[artifact_id] = artifact.to_json()

                        _add_cl_dependency(
                            cl_deps,
                            CustomListName.PROBLEM_TYPES,
                            artifact.body.system.problem_type,
                        )

                        for dataset in artifact.body.data:
                            _add_cl_dependency(
                                cl_deps,
                                CustomListName.CLASSIFICATION,
                                dataset.classification,
                            )

                        for requirement in artifact.body.system_requirements:
                            _add_cl_dependency(
                                cl_deps,
                                CustomListName.QUALITY_ATTRIBUTES,
                                requirement.quality,
                            )
                    elif artifact.body.artifact_type == ArtifactType.TEST_SUITE:
                        suites[artifact_id] = artifact.to_json()
                    else:
                        version_artifacts[artifact_id] = artifact.to_json()

    return output, cl_deps, user_deps


def _export_catalogs(
    selected_catalogs: set[str], catalog_stores: CatalogStoreGroup
) -> tuple[dict[str, Any], dict[CustomListName, set[str]], set[str]]:
    """Export selected catalogs and collect their custom-list dependencies."""
    output_dict: dict[str, Any] = {}
    cl_deps: dict[CustomListName, set[str]] = {}
    user_deps: set[str] = set()

    for catalog_name in selected_catalogs:
        with ManagedCatalogSession(
            catalog_stores.catalogs[catalog_name].session()
        ) as session:
            entries = output_dict[catalog_name] = []

            # Catalogs depend on users in header.creator and header.updater, grab those deps and return them
            for entry in session.entry_mapper.list_details():
                entries.append(entry.to_json())
                if entry.header.creator:
                    user_deps.add(entry.header.creator)
                if entry.header.updater:
                    user_deps.add(entry.header.updater)
                for tag in entry.tags:
                    _add_cl_dependency(cl_deps, CustomListName.TAGS, tag)
                _add_cl_dependency(
                    cl_deps,
                    CustomListName.QUALITY_ATTRIBUTES,
                    entry.quality_attribute,
                )

    return output_dict, cl_deps, user_deps


def _export_custom_lists(
    required_lists: set[CustomListName],
    required_entries: dict[CustomListName, set[str]],
    custom_list_store: CustomListStore,
) -> dict[str, Any]:
    """Export full lists, required entries, and their parents."""
    required_entry_copy = required_entries.copy()
    requested_lists = required_lists | required_entry_copy.keys()

    child_to_parent = {}
    for list_name in requested_lists:
        parent_list = CustomListParentMappings.get_parent_list_name(list_name)
        if parent_list is not None:
            child_to_parent[list_name] = parent_list

    child_lists = set(child_to_parent)
    parent_lists = set(child_to_parent.values())
    remaining_lists = (requested_lists | parent_lists) - child_lists

    ordered_names = sorted(child_lists, key=str) + sorted(
        remaining_lists, key=str
    )

    output: dict[str, Any] = {}
    with ManagedCustomListSession(custom_list_store.session()) as session:
        for list_name in ordered_names:
            export_full_list = list_name in required_lists
            required_names = required_entry_copy.get(list_name)
            if not export_full_list and required_names is None:
                continue

            entries = [
                entry.to_json()
                for entry in session.custom_list_entry_mapper.list_details(
                    CustomListName(list_name)
                )
            ]

            if not export_full_list and required_names is not None:
                entries = [
                    entry
                    for entry in entries
                    if entry["name"] in required_names
                ]
                missing = required_names - {entry["name"] for entry in entries}
                if missing:
                    raise ValueError(
                        f"Missing entries in custom list {list_name}: {sorted(missing)}"
                    )

            output[list_name] = entries

            parent_list = child_to_parent.get(list_name)
            if parent_list is not None:
                parent_names = {
                    entry["parent"] for entry in entries if entry.get("parent")
                }
                if parent_names:
                    required_entry_copy[parent_list] = (
                        required_entry_copy.get(parent_list, set())
                        | parent_names
                    )

    return output


def _export_users(
    user_list: set[str], user_deps: set[str], user_store: UserStore
) -> dict[str, Any]:
    """Return list of users specified in export_spec."""
    output_dict: dict[str, Any] = {}

    with ManagedUserSession(user_store.session()) as user_store_session:
        for user in user_list | user_deps:
            output_dict[user] = user_store_session.user_mapper.read(
                user
            ).to_json()

    return output_dict


def _add_cl_dependency(
    dependencies: dict[CustomListName, set[str]],
    list_name: CustomListName,
    entry_name: str,
) -> None:
    """Add one referenced entry to its custom list."""
    if entry_name:
        dependencies.setdefault(list_name, set()).add(entry_name)


def _add_all_cl_dependencies(
    cur_dependencies: dict[CustomListName, set[str]],
    new_dependencies: dict[CustomListName, set[str]],
) -> None:
    """Add all referenced entries to custom list deps."""
    for list_name, names in new_dependencies.items():
        cur_dependencies.setdefault(list_name, set()).update(names)
