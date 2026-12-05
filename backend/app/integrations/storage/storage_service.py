import os
from pathlib import Path
from uuid import uuid4

from fastapi import HTTPException, status

from app.core.config import settings


ALLOWED_MIME_TYPES = {
    "image/jpeg",
    "image/png",
    "image/webp",
    "application/pdf",
}


class DocumentStorageService:
    """Secure prescription storage abstraction (local encrypted-ready or Azure Blob / S3)."""

    def __init__(self):
        self.base_dir = Path(settings.LOCAL_STORAGE_PATH).resolve()
        self.base_dir.mkdir(parents=True, exist_ok=True)

    def save_prescription_file(
        self,
        *,
        pharmacy_id: str,
        filename: str,
        content: bytes,
        mime_type: str,
    ) -> str:
        if mime_type not in ALLOWED_MIME_TYPES:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Unsupported prescription file type: {mime_type}",
            )
        if len(content) > 10 * 1024 * 1024:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Prescription file exceeds 10MB limit",
            )

        safe_ext = os.path.splitext(os.path.basename(filename))[1] or ".jpg"
        storage_key = f"{pharmacy_id}/{uuid4().hex}{safe_ext}"
        target_path = (self.base_dir / storage_key).resolve()
        if not str(target_path).startswith(str(self.base_dir)):
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid storage path")

        target_path.parent.mkdir(parents=True, exist_ok=True)
        target_path.write_bytes(content)
        return storage_key

    def read_prescription_file(self, storage_key: str) -> bytes:
        target_path = (self.base_dir / storage_key).resolve()
        if not str(target_path).startswith(str(self.base_dir)) or not target_path.exists():
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Prescription file not found")
        return target_path.read_bytes()


storage_service = DocumentStorageService()
