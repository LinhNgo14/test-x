"""
Unit Test Structure Service
Handles unit test structure analysis operations (building structure from UTD IDs, source code IDs)
"""

import logging
from typing import List

from app.core.database import app_db
from app.schemas.unit_test import UNIT_TEST_DESIGN_COLLECTION

logger = logging.getLogger(__name__)


class UnitTestStructureService:
    """Service for unit test structure analysis operations - Singleton pattern"""

    _instance = None
    _initialized = False

    def __new__(cls, repository=None, source_code_repository=None):
        if cls._instance is None:
            cls._instance = super(UnitTestStructureService, cls).__new__(cls)
        return cls._instance

    def __init__(self, repository=None, source_code_repository=None):
        if not UnitTestStructureService._initialized:
            UnitTestStructureService._initialized = True
            logger.info("[UnitTestStructureService] Singleton instance initialized")

        # Always set repositories if provided (allows updating after initialization)
        if repository is not None:
            self.unit_test_repository = repository
        if source_code_repository is not None:
            self.source_code_repository = source_code_repository

    def set_repository(self, repository):
        """Set repository (for backward compatibility)"""
        self.unit_test_repository = repository
        logger.info("[UnitTestStructureService] Repository updated via set_repository")

    @property
    def _source_code_repository(self):
        """Get source code repository with lazy initialization"""
        if not hasattr(self, "source_code_repository") or self.source_code_repository is None:
            self.source_code_repository = app_db.source_code_repository
        return self.source_code_repository

    @property
    def _unit_test_repository(self):
        """Get unit test repository with lazy initialization"""
        if not hasattr(self, "unit_test_repository") or self.unit_test_repository is None:
            self.unit_test_repository = app_db.unit_test_repository
        return self.unit_test_repository

    async def build_structure_from_utd_ids(
        self, project_id: str, utd_ids: list[str]
    ) -> list:
        """Build structure from unit test design IDs"""
        logger.info(
            "[UnitTestStructureService.build_structure_from_utd_ids] Start - project_id=%s, utd_ids_count=%s",
            project_id,
            len(utd_ids) if utd_ids else 0,
        )

        if not project_id or not utd_ids:
            logger.warning("[build_structure_from_utd_ids] Missing required parameters")
            raise ValueError("INVALID_INPUT")

        try:
            documents = await self._source_code_repository.fetch_unit_test_files_by_ids(
                project_id=project_id,
                file_ids=utd_ids,
                collection_name=UNIT_TEST_DESIGN_COLLECTION,
            )

            file_path_map = self._build_file_path_map_from_documents(
                documents, check_deleted=True
            )
            results = self._build_results_from_file_path_map(file_path_map)

            logger.info(
                "[UnitTestStructureService.build_structure_from_utd_ids] Success - results_count=%s",
                len(results),
            )
            return results
        except Exception as e:
            logger.error(
                f"[UnitTestStructureService.build_structure_from_utd_ids] Error - project_id={project_id}: {e}"
            )
            raise

    async def build_structure_from_source_code_ids(
        self,
        project_id: str,
        source_code_ids: list[str],
    ) -> list:
        """Build structure from source code IDs"""
        logger.info(
            "[UnitTestStructureService.build_structure_from_source_code_ids] Start - project_id=%s, source_code_ids_count=%s",
            project_id,
            len(source_code_ids) if source_code_ids else 0,
        )

        if not project_id or not source_code_ids:
            logger.warning(
                "[build_structure_from_source_code_ids] Missing required parameters"
            )
            raise ValueError("INVALID_INPUT")

        try:
            documents = await self._unit_test_repository.find_many(
                {
                    "project_id": project_id,
                    "source_code_id": {"$in": source_code_ids},
                    "deleted_at": None,
                }
            )

            file_path_map = self._build_file_path_map_from_documents(
                documents, check_deleted=False
            )
            results = self._build_results_from_file_path_map(file_path_map)

            logger.info(
                "[UnitTestStructureService.build_structure_from_source_code_ids] Success - results_count=%s",
                len(results),
            )
            return results
        except Exception as e:
            logger.error(
                f"[UnitTestStructureService.build_structure_from_source_code_ids] Error - project_id={project_id}: {e}"
            )
            raise

    async def generate_unit_tests(
        self,
        project_id: str,
        utd_ids: list[str],
        test_framework: str,
    ):
        """Generate unit tests with proper structure"""
        logger.info(
            "[UnitTestStructureService.generate_unit_tests] Start - project_id=%s, utd_ids_count=%s, test_framework=%s",
            project_id,
            len(utd_ids) if utd_ids else 0,
            test_framework,
        )

        if not project_id or not utd_ids or not test_framework:
            logger.warning("[generate_unit_tests] Missing required parameters")
            raise ValueError("INVALID_INPUT")

        try:
            source_structure = await self.build_structure_from_utd_ids(
                project_id=project_id, utd_ids=utd_ids
            )
            task_option = self._build_task_option(test_framework, source_structure)

            logger.info("[UnitTestStructureService.generate_unit_tests] Success")
            return task_option
        except Exception as e:
            logger.error(
                f"[UnitTestStructureService.generate_unit_tests] Error - project_id={project_id}: {e}"
            )
            raise

    # #region Private Helper Functions
    def _build_file_path_map_from_documents(
        self, documents: list, check_deleted: bool = False
    ) -> dict:
        """Build file path map from documents"""
        file_path_map = {}
        for doc in documents:
            if check_deleted and doc.get("deleted_at"):
                continue
            file_path = doc.get("file_path")
            if not file_path:
                continue
            self._ensure_file_path_entry(file_path_map, file_path)
            self._process_document_to_map(file_path_map, file_path, doc)
        return file_path_map

    def _ensure_file_path_entry(self, file_path_map: dict, file_path: str) -> None:
        """Ensure file path entry exists in map"""
        if file_path not in file_path_map:
            file_path_map[file_path] = {"classes": {}, "global_method_ids": []}

    def _process_document_to_map(
        self, file_path_map: dict, file_path: str, doc: dict
    ) -> None:
        """Process document and add to file path map"""
        class_id = doc.get("class_id", "")
        method_id = doc.get("method_id", "")
        if class_id:
            self._add_class_method_to_map(file_path_map, file_path, class_id, method_id)
        else:
            self._add_global_method_to_map(file_path_map, file_path, method_id)

    def _add_class_method_to_map(
        self, file_path_map: dict, file_path: str, class_id: str, method_id: str
    ) -> None:
        """Add class method to file path map"""
        if not method_id:
            return
        classes = file_path_map[file_path]["classes"]
        if class_id not in classes:
            classes[class_id] = []
        if method_id not in classes[class_id]:
            classes[class_id].append(method_id)

    def _add_global_method_to_map(
        self, file_path_map: dict, file_path: str, method_id: str
    ) -> None:
        """Add global method to file path map"""
        if not method_id:
            return
        global_method_ids = file_path_map[file_path]["global_method_ids"]
        if method_id not in global_method_ids:
            global_method_ids.append(method_id)

    def _build_results_from_file_path_map(self, file_path_map: dict) -> list:
        """Build results list from file path map"""
        results = []
        for file_path, data in file_path_map.items():
            classes_list = self._build_classes_list_from_data(data)
            results.append(
                {
                    "file_path": file_path,
                    "classes": classes_list,
                    "global_method_ids": data["global_method_ids"],
                }
            )
        return results

    def _build_classes_list_from_data(self, data: dict) -> list:
        """Build classes list from data"""
        return [
            {"class_id": class_id, "method_ids": method_ids}
            for class_id, method_ids in data["classes"].items()
        ]

    def _build_task_option(self, test_framework: str, source_structure: list) -> dict:
        """Build task option from test framework and source structure"""
        return {
            "test_framework": test_framework,
            "source_structure": source_structure,
        }

    # #endregion


unit_test_structure_service = UnitTestStructureService(
    repository=app_db.unit_test_repository,
    source_code_repository=app_db.source_code_repository
)
