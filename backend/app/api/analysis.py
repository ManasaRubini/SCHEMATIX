from fastapi import APIRouter, Depends, File, Query, UploadFile, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.database.session import get_db
from app.models import User
from app.schemas.analysis import (
    SchemaDetailResponse,
    SchemaUploadResponse,
    SourceAnalysisResponse,
    SourceFileContentResponse,
    SourceUploadResponse,
)
from app.services.analysis_service import (
    get_project_schema,
    get_project_source_analysis,
    get_source_file_content,
    upload_and_analyze_source,
    upload_and_parse_schema,
)

router = APIRouter(prefix="/projects/{project_id}", tags=["Schema & Source Analysis"])


@router.post("/upload/schema", response_model=SchemaUploadResponse, status_code=status.HTTP_201_CREATED)
async def upload_schema(
    project_id: str,
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> SchemaUploadResponse:
    data = await file.read()
    return upload_and_parse_schema(db, current_user, project_id, file.filename or "schema.sql", data)


@router.post("/upload/source", response_model=SourceUploadResponse, status_code=status.HTTP_201_CREATED)
async def upload_source(
    project_id: str,
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> SourceUploadResponse:
    data = await file.read()
    return upload_and_analyze_source(db, current_user, project_id, file.filename or "source.py", data)


@router.get("/schema", response_model=SchemaDetailResponse)
def get_schema(
    project_id: str,
    version_id: str | None = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> SchemaDetailResponse:
    return get_project_schema(db, current_user, project_id, version_id=version_id)


@router.get("/source", response_model=SourceAnalysisResponse)
def get_source_analysis(
    project_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> SourceAnalysisResponse:
    return get_project_source_analysis(db, current_user, project_id)


@router.get("/source/files/{file_id}/content", response_model=SourceFileContentResponse)
def get_file_content(
    project_id: str,
    file_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> SourceFileContentResponse:
    return get_source_file_content(db, current_user, project_id, file_id)
