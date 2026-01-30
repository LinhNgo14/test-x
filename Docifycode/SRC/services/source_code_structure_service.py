"""
Source Code Structure Service
Handles source code structure analysis operations (classes, methods, file structure)
Extends SourceCodeService with structure-specific methods
"""

import logging
from typing import List, Dict, Any

from app.core.database import app_db

logger = logging.getLogger(__name__)


class SourceCodeStructureService:
    """Service for source code structure analysis operations - Singleton pattern"""

    _instance = None
    _initialized = False

    def __new__(cls, repository=None):
        if cls._instance is None:
            cls._instance = super(SourceCodeStructureService, cls).__new__(cls)
        return cls._instance

    def __init__(self, repository=None):
        if not SourceCodeStructureService._initialized:
            SourceCodeStructureService._initialized = True
            logger.info("[SourceCodeStructureService] Singleton instance initialized")

        # Always set repository if provided (allows updating after initialization)
        if repository is not None:
            self.repository = repository

    def set_repository(self, repository):
        """Set repository (for backward compatibility)"""
        self.repository = repository
        logger.info(
            "[SourceCodeStructureService] Repository updated via set_repository"
        )

    @property
    def _repository(self):
        """Get repository with lazy initialization"""
        if not hasattr(self, "repository") or self.repository is None:
            self.repository = app_db.source_code_repository
        return self.repository

    async def get_class_ids_by_file_ids(self, project_id: str, file_ids: list) -> list:
        """Get all class IDs from file IDs"""

        if not project_id or not file_ids:
            logger.warning("[get_class_ids_by_file_ids] Missing required parameters")
            return []

        try:
            class_ids = []
            for file_id in file_ids:
                file_doc = await self._repository.get_source_by_id(project_id, file_id)
                if not file_doc:
                    logger.warning(
                        f"[get_class_ids_by_file_ids] File not found: {file_id}"
                    )
                    continue
                extracted_ids = self._extract_class_ids_from_file_doc(file_doc)
                class_ids.extend(extracted_ids)

            return class_ids
        except Exception as e:
            logger.error(
                f"[get_class_ids_by_file_ids] Error - project_id={project_id}: {e}"
            )
            return []

    async def get_method_ids_by_file_ids(self, project_id: str, file_ids: list) -> list:
        """Get all method IDs from file IDs (including global methods)"""
        logger.info(
            f"[get_method_ids_by_file_ids] Start - project_id={project_id}, file_ids={file_ids}"
        )

        if not project_id or not file_ids:
            logger.warning("[get_method_ids_by_file_ids] Missing required parameters")
            return []

        try:
            method_ids = []
            for file_id in file_ids:
                file_doc = await self._repository.get_source_by_id(project_id, file_id)
                if not file_doc:
                    logger.warning(
                        f"[get_method_ids_by_file_ids] File not found: {file_id}"
                    )
                    continue
                extracted_ids = self._extract_method_ids_from_file_doc(file_doc)
                method_ids.extend(extracted_ids)

            logger.info(
                f"[get_method_ids_by_file_ids] Success - total method_ids={len(method_ids)}"
            )
            return method_ids
        except Exception as e:
            logger.error(
                f"[get_method_ids_by_file_ids] Error - project_id={project_id}: {e}"
            )
            return []

    async def get_class_and_method_structure_by_source_id(
        self, project_id: str, source_id: str
    ) -> dict:
        """
        Return file_path, classes array and global_method_ids
        in required structure
        """
        logger.info(
            "[get_class_and_method_structure_by_source_id] Start - project_id=%s, source_id=%s",
            project_id,
            source_id,
        )

        if not project_id or not source_id:
            logger.warning(
                "[SourceCodeStructureService.get_class_and_method_structure_by_source_id] Missing required parameters"
            )
            raise ValueError("INVALID_INPUT")

        try:
            file_doc = await self._repository.get_source_by_id(
                project_id=project_id,
                file_id=source_id,
            )

            file_path = self._extract_file_path_from_doc(file_doc, source_id)
            classes_list = self._build_classes_structure_from_doc(file_doc)
            global_method_ids = self._extract_global_method_ids_from_doc(file_doc)

            result = {
                "file_path": file_path,
                "classes": classes_list,
                "global_method_ids": global_method_ids,
            }

            logger.info(
                "[SourceCodeStructureService.get_class_and_method_structure_by_source_id] Success - file_path=%s",
                file_path,
            )
            return result
        except Exception as e:
            logger.error(
                f"[SourceCodeStructureService.get_class_and_method_structure_by_source_id] Error - project_id={project_id}, source_id={source_id}: {e}"
            )
            raise

    async def get_structure_by_source_ids(
        self, project_id: str, source_ids: list
    ) -> list:
        """
        Return array of structures (file_path, classes, global_method_ids)
        """
        logger.info(
            "[SourceCodeStructureService.get_structure_by_source_ids] Start - project_id=%s, files count=%s",
            project_id,
            len(source_ids) if source_ids else 0,
        )

        if not project_id or not source_ids:
            logger.warning(
                "[SourceCodeStructureService.get_structure_by_source_ids] Missing required parameters"
            )
            raise ValueError("INVALID_INPUT")

        try:
            unit_test_targets = []
            for source_id in source_ids:
                structure = await self.get_class_and_method_structure_by_source_id(
                    project_id, source_id
                )
                unit_test_targets.append(structure)

            file_paths = self._extract_file_paths_from_structures(unit_test_targets)
            logger.info(
                "[get_structure_by_source_ids] Success - targets count=%s, file_paths=%s",
                len(unit_test_targets),
                file_paths,
            )
            return unit_test_targets
        except Exception as e:
            logger.error(
                f"[SourceCodeStructureService.get_structure_by_source_ids] Error - project_id={project_id}: {e}"
            )
            raise

    # #region Private Helper Functions
    def _extract_class_ids_from_file_doc(self, file_doc: dict) -> list:
        """Extract class IDs from file document"""
        class_ids = []
        for class_item in file_doc.get("classes", []):
            class_id = class_item.get("class_id")
            if class_id:
                class_ids.append(class_id)
        return class_ids

    def _extract_method_ids_from_file_doc(self, file_doc: dict) -> list:
        """Extract method IDs from file document (including global methods)"""
        method_ids = []
        for class_item in file_doc.get("classes", []):
            class_method_ids = self._extract_method_ids_from_class(class_item)
            method_ids.extend(class_method_ids)
        global_method_ids = self._extract_global_method_ids_from_doc(file_doc)
        method_ids.extend(global_method_ids)
        return method_ids

    def _extract_file_path_from_doc(self, file_doc: dict | None, source_id: str) -> str:
        """Extract file path from document"""
        if not file_doc:
            logger.warning(
                f"[_extract_file_path_from_doc] Source file not found: {source_id}"
            )
            return ""
        return file_doc.get("file_path", "")

    def _build_classes_structure_from_doc(self, file_doc: dict | None) -> list:
        """Build classes structure from file document"""
        if not file_doc:
            return []
        classes_list = []
        classes = file_doc.get("classes", [])
        for class_item in classes:
            class_id = class_item.get("class_id")
            if not class_id:
                continue
            method_ids = self._extract_method_ids_from_class(class_item)
            classes_list.append({"class_id": class_id, "method_ids": method_ids})
        return classes_list

    def _extract_method_ids_from_class(self, class_item: dict) -> list:
        """Extract method IDs from class item"""
        method_ids = []
        for method in class_item.get("methods", []):
            method_id = method.get("method_id")
            if method_id:
                method_ids.append(method_id)
        return method_ids

    def _extract_global_method_ids_from_doc(self, file_doc: dict | None) -> list:
        """Extract global method IDs from file document"""
        if not file_doc:
            return []
        global_method_ids = []
        for method in file_doc.get("global_methods", []):
            method_id = method.get("method_id")
            if method_id:
                global_method_ids.append(method_id)
        return global_method_ids

    def _extract_file_paths_from_structures(self, structures: list) -> list:
        """Extract file paths from structures list"""
        file_paths = []
        for structure in structures:
            file_path = structure.get("file_path", "")
            if file_path:
                file_paths.append(file_path)
        return file_paths

    # #endregion


source_code_structure_service = SourceCodeStructureService(
    repository=app_db.source_code_repository
)
