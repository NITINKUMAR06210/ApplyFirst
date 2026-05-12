"""User profile, resume upload, and structured parsing."""

from __future__ import annotations

import asyncio
import re
import uuid
from pathlib import Path

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.db.session import get_session
from app.dependencies import get_current_user
from app.models.resume_upload_history import ResumeUploadHistory
from app.models.user import User
from app.models.user_profile import UserProfile
from app.schemas.profile import ProfilePut, ProfileResponse, ProfileStructured, ResumeHistoryItem
from app.services.llm_resume_parse import parse_resume_structured
from app.services.llm_runtime import load_llm_runtime_from_db
from app.services.local_resume_parse import parse_resume_local
from app.services.resume_extract import extract_resume_text

router = APIRouter()

STATUS_EMPTY = "empty"
STATUS_COMPLETED_LOCAL = "completed_local"
STATUS_COMPLETED_HYBRID = "completed_hybrid"
STATUS_FAILED = "failed"

_ALLOWED_SUFFIXES = {".pdf", ".docx"}
_ALLOWED_MIME = {
    "application/pdf",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
}


def _safe_filename(name: str) -> str:
    base = Path(name).name
    cleaned = re.sub(r"[^a-zA-Z0-9._-]+", "_", base).strip("._") or "resume"
    return cleaned[:180]


async def _unlink_relative(rel: str | None) -> None:
    if not rel:
        return
    path = settings.upload_root / rel
    await asyncio.to_thread(lambda p=path: p.unlink(missing_ok=True))


async def _write_upload(rel: str, data: bytes) -> None:
    dest = settings.upload_root / rel

    def _ensure_and_write() -> None:
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(data)

    await asyncio.to_thread(_ensure_and_write)


async def _read_existing_upload_bytes(rel: str | None) -> bytes | None:
    if not rel:
        return None
    path = settings.upload_root / rel
    if not path.exists():
        return None
    return await asyncio.to_thread(path.read_bytes)


async def _get_or_create_profile(session: AsyncSession, user_id: uuid.UUID) -> UserProfile:
    result = await session.execute(select(UserProfile).where(UserProfile.user_id == user_id))
    row = result.scalar_one_or_none()
    if row:
        return row
    row = UserProfile(user_id=user_id, parsing_status=STATUS_EMPTY)
    session.add(row)
    await session.flush()
    return row


async def _prune_history(session: AsyncSession, user_id: uuid.UUID, keep: int = 3) -> None:
    result = await session.execute(
        select(ResumeUploadHistory)
        .where(ResumeUploadHistory.user_id == user_id)
        .order_by(ResumeUploadHistory.created_at.desc()),
    )
    rows = result.scalars().all()
    for stale in rows[keep:]:
        await session.delete(stale)


def _preview_text(raw: str | None, limit: int = 1200) -> str | None:
    if not raw:
        return None
    raw = raw.strip()
    if len(raw) <= limit:
        return raw
    return raw[:limit] + "…"


def _text_counts(raw: str | None) -> tuple[int, int]:
    if not raw:
        return 0, 0
    lines = [ln for ln in raw.splitlines() if ln.strip()]
    return len(raw), len(lines)


async def _history_items(session: AsyncSession, user_id: uuid.UUID) -> list[ResumeHistoryItem]:
    result = await session.execute(
        select(ResumeUploadHistory)
        .where(ResumeUploadHistory.user_id == user_id)
        .order_by(ResumeUploadHistory.created_at.desc())
        .limit(10),
    )
    rows = result.scalars().all()
    return [
        ResumeHistoryItem(
            id=str(h.id),
            original_filename=h.original_filename,
            mime_type=h.mime_type,
            created_at=h.created_at.isoformat(),
        )
        for h in rows
    ]


async def _build_response(session: AsyncSession, profile: UserProfile, user_id: uuid.UUID) -> ProfileResponse:
    structured = None
    if profile.structured_data:
        structured = ProfileStructured.model_validate(profile.structured_data)
    history = await _history_items(session, user_id)
    total_chars, total_lines = _text_counts(profile.raw_extracted_text)
    return ProfileResponse(
        parsing_status=profile.parsing_status,
        parsing_error=profile.parsing_error,
        confidence_preview=profile.confidence_preview,
        original_filename=profile.original_filename,
        mime_type=profile.mime_type,
        has_resume_file=bool(profile.stored_relative_path),
        structured=structured,
        raw_extracted_preview=_preview_text(profile.raw_extracted_text),
        raw_extracted_total_chars=total_chars,
        raw_extracted_total_lines=total_lines,
        resume_history=history,
    )


async def _run_local_parse(profile: UserProfile, text: str) -> None:
    try:
        local_structured, local_preview = parse_resume_local(text)
        profile.structured_data = local_structured
        profile.confidence_preview = local_preview
        profile.parsing_status = STATUS_COMPLETED_LOCAL
        profile.parsing_error = None
    except Exception as exc:  # noqa: BLE001 — surface message to client
        profile.parsing_status = STATUS_FAILED
        profile.parsing_error = f"Local resume parsing failed: {exc}"
        profile.confidence_preview = None
        profile.structured_data = None


def _merge_structured(local_structured: dict, llm_structured: dict) -> dict:
    """Prefer richer LLM fields but keep local values where LLM leaves blanks."""

    merged: dict = {
        "summary": llm_structured.get("summary") or local_structured.get("summary"),
        "skills": llm_structured.get("skills") or local_structured.get("skills") or [],
        "experience": llm_structured.get("experience") or local_structured.get("experience") or [],
        "education": llm_structured.get("education") or local_structured.get("education") or [],
        "projects": llm_structured.get("projects") or local_structured.get("projects") or [],
    }
    return ProfileStructured.model_validate(merged).model_dump(mode="json")


async def _try_llm_enrichment(session: AsyncSession, profile: UserProfile, user_id: uuid.UUID, text: str) -> None:
    """
    Optional second pass:
    - If LLM is configured and succeeds, enrich structured fields.
    - If not configured/fails, keep local parse output untouched.
    """

    runtime, load_err = await load_llm_runtime_from_db(session, user_id)
    if load_err:
        profile.parsing_error = load_err
        return
    if runtime is None or not profile.structured_data:
        return

    try:
        llm_structured, llm_preview = await parse_resume_structured(runtime, text)
        profile.structured_data = _merge_structured(profile.structured_data, llm_structured)
        profile.confidence_preview = llm_preview or profile.confidence_preview
        profile.parsing_status = STATUS_COMPLETED_HYBRID
        profile.parsing_error = None
    except Exception as exc:  # noqa: BLE001
        # Keep local parse result and communicate fallback.
        msg = str(exc)
        if "401" in msg or "Unauthorized" in msg:
            profile.parsing_error = (
                "LLM enrichment skipped (401 Unauthorized). Local extraction and pre-fill were used."
            )
        else:
            profile.parsing_error = f"LLM enrichment skipped; fallback to local pre-fill. Details: {msg}"


@router.get("", response_model=ProfileResponse)
async def get_profile(session: AsyncSession = Depends(get_session), user: User = Depends(get_current_user)):
    profile = await _get_or_create_profile(session, user.id)
    await session.commit()
    await session.refresh(profile)
    return await _build_response(session, profile, user.id)


@router.put("", response_model=ProfileResponse)
async def put_profile(
    body: ProfilePut,
    session: AsyncSession = Depends(get_session),
    user: User = Depends(get_current_user),
):
    profile = await _get_or_create_profile(session, user.id)
    profile.structured_data = body.structured.model_dump(mode="json")
    profile.parsing_status = STATUS_COMPLETED_LOCAL
    profile.parsing_error = None
    await session.commit()
    await session.refresh(profile)
    return await _build_response(session, profile, user.id)


@router.post("/resume", response_model=ProfileResponse)
async def upload_resume(
    session: AsyncSession = Depends(get_session),
    user: User = Depends(get_current_user),
    file: UploadFile = File(...),
):
    suffix = Path(file.filename or "").suffix.lower()
    if suffix not in _ALLOWED_SUFFIXES:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail="Upload a PDF or DOCX resume.")

    raw = await file.read()
    if len(raw) > settings.resume_max_bytes:
        raise HTTPException(status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, detail="Resume exceeds maximum upload size.")

    mime = file.content_type or ""
    if mime and mime not in _ALLOWED_MIME and mime != "application/octet-stream":
        # browsers sometimes send octet-stream; still validate by suffix above
        pass

    try:
        extracted = extract_resume_text(raw, mime or None, file.filename or "")
    except ValueError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    profile = await _get_or_create_profile(session, user.id)
    existing_raw = await _read_existing_upload_bytes(profile.stored_relative_path)
    if existing_raw is not None and existing_raw == raw:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            detail=(
                "Duplicate resume found: this file is identical to the currently uploaded resume. "
                "Delete the previous file (or upload an updated version) and try again."
            ),
        )

    if profile.original_filename or profile.structured_data is not None:
        snap = ResumeUploadHistory(
            user_id=user.id,
            original_filename=profile.original_filename or "previous_resume",
            structured_snapshot=profile.structured_data,
            mime_type=profile.mime_type,
        )
        session.add(snap)
        await session.flush()

    old_rel = profile.stored_relative_path
    safe_name = _safe_filename(file.filename or "resume.pdf")
    rel_path = f"{user.id}/{uuid.uuid4().hex}_{safe_name}"

    await _write_upload(rel_path, raw)
    if old_rel and old_rel != rel_path:
        await _unlink_relative(old_rel)

    profile.original_filename = file.filename or safe_name
    profile.stored_relative_path = rel_path
    profile.mime_type = mime or None
    profile.raw_extracted_text = extracted

    await _prune_history(session, user.id)
    await session.flush()

    await _run_local_parse(profile, extracted)
    await _try_llm_enrichment(session, profile, user.id, extracted)

    await session.commit()
    await session.refresh(profile)
    return await _build_response(session, profile, user.id)


@router.post("/reparse", response_model=ProfileResponse)
async def reparse_profile(
    session: AsyncSession = Depends(get_session),
    user: User = Depends(get_current_user),
):
    profile = await _get_or_create_profile(session, user.id)
    if not profile.raw_extracted_text:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST,
            detail="No extracted resume text available. Upload a resume first.",
        )
    await _run_local_parse(profile, profile.raw_extracted_text)
    await _try_llm_enrichment(session, profile, user.id, profile.raw_extracted_text)
    await session.commit()
    await session.refresh(profile)
    return await _build_response(session, profile, user.id)


@router.delete("/resume", response_model=ProfileResponse)
async def delete_current_resume(
    session: AsyncSession = Depends(get_session),
    user: User = Depends(get_current_user),
):
    profile = await _get_or_create_profile(session, user.id)
    await _unlink_relative(profile.stored_relative_path)
    profile.stored_relative_path = None
    profile.original_filename = None
    profile.mime_type = None
    profile.raw_extracted_text = None
    profile.structured_data = None
    profile.confidence_preview = None
    profile.parsing_status = STATUS_EMPTY
    profile.parsing_error = None
    # Clear historical snapshots as part of full profile reset when current resume is deleted.
    await session.execute(delete(ResumeUploadHistory).where(ResumeUploadHistory.user_id == user.id))
    await session.commit()
    await session.refresh(profile)
    return await _build_response(session, profile, user.id)


@router.delete("/history/{history_id}", response_model=ProfileResponse)
async def delete_resume_history_item(
    history_id: str,
    session: AsyncSession = Depends(get_session),
    user: User = Depends(get_current_user),
):
    try:
        hid = uuid.UUID(history_id)
    except ValueError:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail="Invalid history item id") from None

    q = await session.execute(
        select(ResumeUploadHistory).where(
            ResumeUploadHistory.id == hid,
            ResumeUploadHistory.user_id == user.id,
        )
    )
    item = q.scalar_one_or_none()
    if item is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Snapshot not found")

    await session.delete(item)
    profile = await _get_or_create_profile(session, user.id)
    await session.commit()
    await session.refresh(profile)
    return await _build_response(session, profile, user.id)


