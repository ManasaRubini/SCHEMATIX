from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

DatabaseType = Literal["postgresql"]
ProgrammingLanguage = Literal["python", "java", "sql", "mixed"]
ApplicationType = Literal["backend_api", "web_app", "microservice", "data_pipeline", "other"]


class ProjectCreateRequest(BaseModel):
    name: str = Field(..., min_length=2, max_length=140)
    description: str | None = Field(default=None, max_length=2000)
    database_type: DatabaseType = "postgresql"
    programming_language: ProgrammingLanguage = "python"
    application_type: ApplicationType = "backend_api"


class ProjectUpdateRequest(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=140)
    description: str | None = Field(default=None, max_length=2000)
    database_type: DatabaseType | None = None
    programming_language: ProgrammingLanguage | None = None
    application_type: ApplicationType | None = None


class ProjectResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    owner_id: str
    name: str
    description: str | None = None
    database_type: str
    programming_language: str = "python"
    application_type: str = "backend_api"
    status: str
    health_status: str = "Not Analyzed"
    last_analyzed_at: datetime | None = None
    created_at: datetime
    updated_at: datetime
    file_count: int = 0
    schema_version_count: int = 0
    table_count: int = 0
    query_count: int = 0
    analysis_count: int = 0
    component_count: int = 0
    dependency_count: int = 0


class ProjectListResponse(BaseModel):
    items: list[ProjectResponse]
    total: int
