"""Authenticated, user-scoped file upload, listing, deletion, and OCR endpoints."""

from __future__ import annotations

from typing import List

from fastapi import APIRouter, Depends, File, UploadFile

from app.core.config import get_settings
from app.core.exceptions import FileValidationError
from app.core.security import get_current_user
from app.schemas.api import (
    OCRFileResult,
    OCRRequest,
    OCRResponse,
    UploadedFileInfo,
    UploadResponse,
)
from app.services.file_service import get_file_service
from app.services.ocr_service import get_ocr_service

router = APIRouter(prefix="/api/files", tags=["Files & OCR"])


@router.post("/upload", response_model=UploadResponse)
async def upload_files(
    files: List[UploadFile] = File(...),
    current_user: dict = Depends(get_current_user),
) -> UploadResponse:
    settings = get_settings()
    if len(files) > settings.max_files_per_upload:
        raise FileValidationError(
            f"Too many files in one upload. Maximum allowed is {settings.max_files_per_upload}."
        )
    file_service = get_file_service()
    saved: List[UploadedFileInfo] = []
    for upload in files:
        saved.append(await file_service.save_upload(user_id=current_user["id"], upload=upload))
    return UploadResponse(files=saved)


@router.get("", response_model=List[UploadedFileInfo])
async def list_uploaded_files(
    current_user: dict = Depends(get_current_user),
) -> List[UploadedFileInfo]:
    return get_file_service().list_files(user_id=current_user["id"])


@router.delete("/{file_id}")
async def delete_uploaded_file(
    file_id: str,
    current_user: dict = Depends(get_current_user),
) -> dict:
    deleted = get_file_service().delete_file(user_id=current_user["id"], file_id=file_id)
    return {"deleted": deleted, "file_id": file_id}


@router.post("/ocr", response_model=OCRResponse)
async def run_ocr(
    req: OCRRequest,
    current_user: dict = Depends(get_current_user),
) -> OCRResponse:
    settings = get_settings()
    if len(req.file_ids) > settings.max_files_per_upload:
        raise FileValidationError(
            f"Too many files requested for OCR. Maximum allowed is {settings.max_files_per_upload}."
        )

    user_id = current_user["id"]
    file_service = get_file_service()
    ocr_service = get_ocr_service()

    results: List[OCRFileResult] = []
    combined_parts: List[str] = []
    warnings: List[str] = []

    for file_id in req.file_ids:
        info, path = file_service.get_file(user_id=user_id, file_id=file_id)
        file_service.update_status(user_id=user_id, file_id=file_id, status="processing")

        result = ocr_service.extract_from_file(
            file_id=info.file_id,
            filename=info.filename,
            file_path=path,
            extension=info.extension,
            prefer_pdf_text_layer=req.prefer_pdf_text_layer,
            preserve_layout=req.preserve_layout,
        )
        file_service.update_status(user_id=user_id, file_id=file_id, status=result.status)
        results.append(result)
        warnings.extend(result.warnings)

        if result.extracted_text.strip():
            header = f"=== {info.filename} ===\n" if len(req.file_ids) > 1 else ""
            combined_parts.append(f"{header}{result.extracted_text.strip()}")

    return OCRResponse(
        combined_text="\n\n".join(combined_parts),
        results=results,
        warnings=warnings,
    )
