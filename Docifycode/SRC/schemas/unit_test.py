"""
Unit Test schemas for API requests and responses
"""

import logging
from typing import Optional, Dict, Any, Literal
from pydantic import BaseModel, Field, field_validator
from datetime import datetime

# Import collection constants from Common
from cec_docifycode_common.utils.collection_constants import (
    UNIT_TEST_DESIGN_COLLECTION,
    UNIT_TEST_CODE_COLLECTION,
    UNIT_TEST_COLLECTION_MAP,
)

logger = logging.getLogger(__name__)


# #region UnitTestDesign Schemas
class UnitTestDesignItem(BaseModel):
    """Unit Test Design item response schema"""

    id: str = Field(..., description="Unit test design ID (UUID7)")
    project_id: str = Field(..., description="Project ID")
    source_code_id: str = Field(..., description="Source code ID")
    class_id: str = Field(..., description="Class ID")
    method_id: str = Field(..., description="Method ID")
    file_name: str = Field(..., description="File name")
    unit_test_design_json: Optional[str] = Field(
        None, description="Unit test design JSON content"
    )
    decision_table: Optional[str] = Field(None, description="Decision table")
    test_pattern: Optional[str] = Field(None, description="Test pattern")
    commit_id: Optional[str] = Field(None, description="Commit ID")
    sync_status: Optional[str] = Field(None, description="Sync status")
    collection_name: str = Field(
        default=UNIT_TEST_DESIGN_COLLECTION, description="Collection name"
    )
    created_at: Optional[datetime] = Field(
        None, description="Created timestamp (ISO 8601)"
    )
    updated_at: Optional[datetime] = Field(
        None, description="Updated timestamp (ISO 8601)"
    )
    deleted_at: Optional[datetime] = Field(
        None, description="Deleted timestamp (ISO 8601)"
    )

    class Config:
        json_schema_extra = {
            "example": {
                "id": "0123456789abcdef01234567",
                "project_id": "0123456789abcdef01234567",
                "source_code_id": "0123456789abcdef01234567",
                "class_id": "class_123",
                "method_id": "method_123",
                "file_name": "UserServiceTest.json",
                "unit_test_design_json": '{"test_cases": [...]}',
                "decision_table": "| Input | Expected Output |\n|-------|----------------|\n| valid | success |",
                "test_pattern": "| Test Case | Input | Expected |\n|-----------|-------|----------|\n| TC1 | user1 | success |",
                "commit_id": "a1b2c3d4e5f6g7h8i9j0k1l2",
                "sync_status": "synced",
                "collection_name": "unit_test_design",
                "created_at": "2024-01-01T00:00:00Z",
                "updated_at": "2024-01-01T00:00:00Z",
                "deleted_at": None,
            }
        }


# #endregion


# #region UnitTestCode Schemas
class UnitTestCodeItem(BaseModel):
    """Unit Test Code item response schema"""

    id: str = Field(..., description="Unit test code ID (UUID7)")
    project_id: str = Field(..., description="Project ID")
    source_code_id: str = Field(..., description="Source code ID")
    class_id: str = Field(..., description="Class ID")
    method_id: str = Field(..., description="Method ID")
    file_name: str = Field(..., description="File name")
    decision_table: Optional[str] = Field(None, description="Decision table")
    test_pattern: Optional[str] = Field(None, description="Test pattern")
    commit_id: Optional[str] = Field(None, description="Commit ID")
    sync_status: Optional[str] = Field(None, description="Sync status")
    collection_name: str = Field(
        default=UNIT_TEST_CODE_COLLECTION, description="Collection name"
    )
    created_at: Optional[datetime] = Field(
        None, description="Created timestamp (ISO 8601)"
    )
    updated_at: Optional[datetime] = Field(
        None, description="Updated timestamp (ISO 8601)"
    )
    deleted_at: Optional[datetime] = Field(
        None, description="Deleted timestamp (ISO 8601)"
    )

    class Config:
        json_schema_extra = {
            "example": {
                "id": "0123456789abcdef01234567",
                "project_id": "0123456789abcdef01234567",
                "source_code_id": "0123456789abcdef01234567",
                "class_id": "class_123",
                "method_id": "method_123",
                "file_name": "UserServiceTest.java",
                "decision_table": "| Input | Expected Output |\n|-------|----------------|\n| valid | success |",
                "test_pattern": "| Test Case | Input | Expected |\n|-----------|-------|----------|\n| TC1 | user1 | success |",
                "commit_id": "a1b2c3d4e5f6g7h8i9j0k1l2",
                "sync_status": "synced",
                "collection_name": "unit_test_code",
                "created_at": "2024-01-01T00:00:00Z",
                "updated_at": "2024-01-01T00:00:00Z",
                "deleted_at": None,
            }
        }


# #endregion


# #region Legacy Schemas (for backward compatibility)
class UnitTestCreate(BaseModel):
    """Schema for creating a unit test (Legacy - for backward compatibility)"""

    unit_test_id: str = Field(..., description="UUID7, unique identifier")
    project_id: str = Field(..., description="Reference to project.project_id")
    user_id: str = Field(..., description="Reference to user.user_id")
    username: str = Field(..., description="Username")
    test_name: str = Field(..., description="Test name")
    test_content: str = Field(..., description="Test content")
    framework: str = Field(..., description="Testing framework")

    class Config:
        pass


class UnitTestUpdate(BaseModel):
    """Schema for updating a unit test (Legacy - for backward compatibility)"""

    test_name: Optional[str] = None
    test_content: Optional[str] = None
    framework: Optional[str] = None

    class Config:
        pass


class UnitTestResponse(BaseModel):
    """Schema for unit test response (Legacy - for backward compatibility)"""

    unit_test_id: str
    project_id: str
    user_id: str
    username: str
    test_name: str
    test_content: str
    framework: str
    created_at: str
    updated_at: str
    deleted_at: Optional[str]

    class Config:
        pass


# #endregion


# #region Generate Unit Test Schema
class GenerateUnitTestRequest(BaseModel):
    """Schema for generating unit tests"""

    input_source: Literal["detail_design", "source_code"] = Field(
        ...,
        description="Source type: 'detail_design' for detail design documents or 'source_code' for source code files",
    )

    user_name: Optional[str] = Field(
        None, description="Git username for repository access (optional)"
    )

    token_password: Optional[str] = Field(
        None, description="GitHub Personal Access Token (PAT) (optional)"
    )

    task_options: Optional[Dict[str, Any]] = Field(
        default=None,
        description=(
            "Optional dictionary of task options containing: "
            "source_id (list of file paths), class_ids (list of class IDs), "
            "method_ids (list of method IDs), test_framework (test framework name)."
        ),
    )

    @field_validator("task_options")
    @classmethod
    def validate_task_options(cls, v):
        if v is not None:
            return v

        # test_framework
        test_framework = v.get("test_framework")
        if not test_framework:
            raise ValueError("test_framework is required and cannot be empty")

        # source_id
        if "source_id" not in v:
            raise ValueError("source_id is required in task_options")

        source_id = v.get("source_id")
        if not isinstance(source_id, list) or len(source_id) == 0:
            raise ValueError("source_id cannot be empty")

        return v

    class Config:
        json_schema_extra = {
            "example": {
                "input_source": "source_code",
                "user_name": "cec",
                "token_password": "ghp_xxxxxx",
                "task_options": {
                    "source_id": ["path/to/file1.java", "path/to/file2.java"],
                    "test_framework": "JUnit",
                },
            }
        }


class GenerateUnitTestCodeRequest(BaseModel):
    """Schema for generating unit test code"""

    input_source: Literal["unit_test_design"] = Field(
        ...,
        description="Source type: 'unit_test_design' for unit test design documents",
    )

    task_options: Optional[Dict[str, Any]] = Field(
        default=None,
        description=(
            "Optional dictionary of task options containing: "
            "utd_ids (list of UTD document IDs) or source_id (list of file paths), "
            "test_framework (test framework name)."
        ),
    )

    @field_validator("task_options")
    @classmethod
    def validate_task_options(cls, v):
        if v is None:
            return v

        # Validate test_framework
        test_framework = v.get("test_framework")
        if not test_framework:
            raise ValueError("test_framework is required and cannot be empty")

        has_utd_ids = "utd_ids" in v
        has_source_id = "source_id" in v

        if not has_utd_ids and not has_source_id:
            return v

        # Validate type nếu có
        if has_utd_ids:
            utd_ids = v.get("utd_ids")
            if not isinstance(utd_ids, list):
                raise ValueError("utd_ids must be a list")

        if has_source_id:
            source_id = v.get("source_id")
            if not isinstance(source_id, list):
                raise ValueError("source_id must be a list")

        return v

    class Config:
        json_schema_extra = {
            "example": {
                "input_source": "unit_test_design",
                "task_options": {
                    "utd_ids": ["utd_id_1", "utd_id_2"],
                    "test_framework": "JUnit",
                },
            }
        }


# #endregion
