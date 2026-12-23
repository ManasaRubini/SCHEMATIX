import hashlib
import shutil
import zipfile
from dataclasses import dataclass
from pathlib import Path, PurePosixPath

from fastapi import HTTPException, status

from app.core.config import settings

ALLOWED_SCHEMA_EXTENSIONS = {".sql"}
ALLOWED_SOURCE_EXTENSIONS = {".py", ".java", ".sql", ".zip"}
EXTRACTABLE_SOURCE_EXTENSIONS = {".py", ".java", ".sql"}

MAX_ZIP_FILES = 250
MAX_ZIP_UNCOMPRESSED_BYTES = 50 * 1024 * 1024  # 50 MB uncompressed cap


@dataclass
class StoredFileResult:
    original_filename: str
    relative_path: str
    storage_path: str
    file_extension: str
    file_size_bytes: int
    sha256_hash: str
    content_bytes: bytes


def get_project_storage_dir(project_id: str) -> Path:
    """Return the isolated storage directory path for a specific project."""
    base = settings.upload_path.resolve()
    target = (base / project_id).resolve()
    if base not in target.parents:
        raise ValueError("Invalid project storage path.")
    return target


def remove_project_storage(project_id: str) -> None:
    """Safely remove a project's uploaded files directory if it exists."""
    target = get_project_storage_dir(project_id)
    if target.exists() and target.is_dir():
        shutil.rmtree(target, ignore_errors=True)


def compute_sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _sanitize_relative_path(raw_name: str) -> str:
    normalized = raw_name.replace("\\", "/").lstrip("/")
    pure = PurePosixPath(normalized)
    if pure.is_absolute() or ".." in pure.parts:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsafe file path rejected: {raw_name}",
        )
    parts = [p for p in pure.parts if p not in ("", ".")]
    if not parts:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid empty filename.",
        )
    return "/".join(parts)


def _write_bytes_safely(root_dir: Path, relative_path: str, data: bytes) -> Path:
    root_resolved = root_dir.resolve()
    dest = (root_resolved / relative_path).resolve()
    if root_resolved not in dest.parents and dest != root_resolved:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Path traversal detected while saving uploaded file.",
        )
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(data)
    return dest


def save_schema_upload(project_id: str, filename: str, data: bytes) -> StoredFileResult:
    max_bytes = settings.MAX_UPLOAD_SIZE_MB * 1024 * 1024
    if len(data) == 0:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Uploaded file is empty.")
    if len(data) > max_bytes:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"File exceeds maximum size limit of {settings.MAX_UPLOAD_SIZE_MB} MB.",
        )

    safe_rel = _sanitize_relative_path(filename)
    ext = Path(safe_rel).suffix.lower()
    if ext not in ALLOWED_SCHEMA_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only PostgreSQL .sql schema files are supported for schema upload.",
        )

    digest = compute_sha256(data)
    storage_dir = get_project_storage_dir(project_id) / "schemas"
    stored_rel = f"{digest[:12]}_{Path(safe_rel).name}"
    dest = _write_bytes_safely(storage_dir, stored_rel, data)

    return StoredFileResult(
        original_filename=Path(safe_rel).name,
        relative_path=safe_rel,
        storage_path=str(dest),
        file_extension=ext,
        file_size_bytes=len(data),
        sha256_hash=digest,
        content_bytes=data,
    )


def save_source_upload(
    project_id: str,
    filename: str,
    data: bytes,
) -> tuple[list[StoredFileResult], list[str]]:
    """Save a .py, .java, .sql, or .zip upload safely. Returns (stored_files, skipped_notes)."""
    max_bytes = settings.MAX_UPLOAD_SIZE_MB * 1024 * 1024
    if len(data) == 0:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Uploaded file is empty.")
    if len(data) > max_bytes:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"File exceeds maximum size limit of {settings.MAX_UPLOAD_SIZE_MB} MB.",
        )

    safe_rel = _sanitize_relative_path(filename)
    ext = Path(safe_rel).suffix.lower()
    if ext not in ALLOWED_SOURCE_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Unsupported file type. Allowed types: .py, .java, .sql, .zip.",
        )

    source_dir = get_project_storage_dir(project_id) / "source"
    skipped: list[str] = []

    if ext != ".zip":
        digest = compute_sha256(data)
        dest = _write_bytes_safely(source_dir, safe_rel, data)
        return (
            [
                StoredFileResult(
                    original_filename=Path(safe_rel).name,
                    relative_path=safe_rel,
                    storage_path=str(dest),
                    file_extension=ext,
                    file_size_bytes=len(data),
                    sha256_hash=digest,
                    content_bytes=data,
                )
            ],
            skipped,
        )

    # Safe ZIP extraction with zip-slip and zip-bomb checks
    import io

    if not zipfile.is_zipfile(io.BytesIO(data)):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded .zip file is corrupted or not a valid ZIP archive.",
        )

    stored_files: list[StoredFileResult] = []
    total_uncompressed = 0
    extracted_count = 0

    with zipfile.ZipFile(io.BytesIO(data), "r") as zf:
        for info in zf.infolist():
            if info.is_dir():
                continue

            # Detect symlink entries in POSIX ZIP metadata
            is_symlink = ((info.external_attr >> 16) & 0o170000) == 0o120000
            if is_symlink:
                skipped.append(f"Skipped symbolic link: {info.filename}")
                continue

            member_rel = _sanitize_relative_path(info.filename)
            if member_rel.startswith("__MACOSX/") or Path(member_rel).name.startswith("."):
                continue

            member_ext = Path(member_rel).suffix.lower()
            if member_ext not in EXTRACTABLE_SOURCE_EXTENSIONS:
                skipped.append(f"Skipped unsupported file: {member_rel}")
                continue

            extracted_count += 1
            if extracted_count > MAX_ZIP_FILES:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"ZIP archive contains more than {MAX_ZIP_FILES} supported source files.",
                )

            total_uncompressed += info.file_size
            if total_uncompressed > MAX_ZIP_UNCOMPRESSED_BYTES:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="ZIP archive exceeds the maximum allowed uncompressed size (50 MB).",
                )

            file_bytes = zf.read(info)
            digest = compute_sha256(file_bytes)
            dest = _write_bytes_safely(source_dir, member_rel, file_bytes)
            stored_files.append(
                StoredFileResult(
                    original_filename=Path(member_rel).name,
                    relative_path=member_rel,
                    storage_path=str(dest),
                    file_extension=member_ext,
                    file_size_bytes=len(file_bytes),
                    sha256_hash=digest,
                    content_bytes=file_bytes,
                )
            )

    if not stored_files:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="ZIP archive contained no supported .py, .java, or .sql files.",
        )

    return stored_files, skipped
