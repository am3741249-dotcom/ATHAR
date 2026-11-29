import hashlib
import uuid
from datetime import datetime
from decimal import Decimal
from typing import Literal

from fastapi import APIRouter, Depends, File, Form, UploadFile, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.adapters.pdf_parser import extract_courses_from_pdf_bytes
from app.adapters.queue_db import DBTaskQueueAdapter
from app.adapters.storage_local import LocalDiskStorageAdapter
from app.core.config import settings
from app.core.exceptions import AtharError
from app.db.session import AsyncSessionLocal, get_db
from app.modules.auth.dependencies import require_student
from app.modules.auth.models import User
from app.modules.catalog.models import Major
from app.modules.plans.models import ExtractedCourse, UploadedPlan

router = APIRouter(prefix="/plans", tags=["student-plans"])

storage = LocalDiskStorageAdapter()
task_queue = DBTaskQueueAdapter(AsyncSessionLocal)


class ExtractedCourseOut(BaseModel):
    id: uuid.UUID
    raw_code: str | None
    raw_title: str
    raw_credits: Decimal | None
    raw_status: str
    source_page: int
    source_snippet: str
    snippet_verified_in_pdf: bool
    extraction_confidence: Decimal
    student_verified: bool
    student_edited: bool


class UploadedPlanOut(BaseModel):
    id: uuid.UUID
    major_id: uuid.UUID
    university_id: uuid.UUID | None
    original_filename: str
    file_size_bytes: int
    page_count: int | None
    extraction_status: str
    error_message_ar: str | None
    created_at: datetime
    extracted_courses: list[ExtractedCourseOut] = []


class ExtractedCoursePatchItem(BaseModel):
    id: uuid.UUID | None = None
    action: Literal["upsert", "delete"] = "upsert"
    raw_code: str | None = Field(default=None, max_length=50)
    raw_title: str = Field(min_length=2, max_length=255)
    raw_credits: Decimal | None = Field(default=None, gt=0, le=12)
    raw_status: Literal["passed", "in_progress", "remaining", "unknown"] = "passed"
    source_page: int = Field(default=1, ge=1)
    source_snippet: str = Field(default="تمت الإضافة أو التعديل يدويًا من قبل الطالب", min_length=2)


class VerifyExtractedCoursesRequest(BaseModel):
    courses: list[ExtractedCoursePatchItem] = Field(min_length=1)
    approve_all: bool = True


async def extract_plan_into_db(db: AsyncSession, plan: UploadedPlan) -> None:
    plan.extraction_status = "processing"
    await db.flush()

    try:
        pdf_bytes = await storage.read_bytes(plan.storage_key)
        result = extract_courses_from_pdf_bytes(pdf_bytes, max_pages=settings.max_pdf_pages)
        plan.page_count = result.page_count
        if result.is_scanned_without_text:
            plan.extraction_status = "scanned_unsupported"
            plan.error_message_ar = (
                "الملف المرفوع عبارة عن صور ممسوحة ضوئيًا بدون طبقة نصية. "
                "تجنبًا لاختلاق أي مقررات غير دقيقة، يرجى رفع نسخة PDF نصية أصلية أو إدخال المقررات يدويًا."
            )
        else:
            for cand in result.courses:
                db.add(
                    ExtractedCourse(
                        uploaded_plan_id=plan.id,
                        raw_code=cand.raw_code,
                        raw_title=cand.raw_title,
                        raw_credits=cand.raw_credits,
                        raw_status=cand.raw_status,
                        source_page=cand.source_page,
                        source_snippet=cand.source_snippet,
                        snippet_verified_in_pdf=cand.snippet_verified_in_pdf,
                        extraction_confidence=cand.extraction_confidence,
                        student_verified=False,
                        student_edited=False,
                    )
                )
            plan.extraction_status = "extracted"
        await db.commit()
    except Exception as exc:
        plan.extraction_status = "failed"
        plan.error_message_ar = f"تعذر استخراج بيانات الملف: {exc}"
        await db.commit()


async def run_pdf_extraction_job(plan_id: uuid.UUID) -> None:
    async with AsyncSessionLocal() as db:
        plan = await db.get(UploadedPlan, plan_id)
        if not plan:
            return
        await extract_plan_into_db(db, plan)


@router.post("/upload", status_code=status.HTTP_202_ACCEPTED)
async def upload_student_plan(
    major_id: uuid.UUID = Form(...),
    university_id: uuid.UUID | None = Form(default=None),
    file: UploadFile = File(...),
    sync_extract: bool = Form(default=False),
    current_user: User = Depends(require_student),
    db: AsyncSession = Depends(get_db),
):
    major = await db.get(Major, major_id)
    if not major or not major.is_active:
        raise AtharError(status_code=404, code="MAJOR_NOT_FOUND", message_ar="التخصص المحدد غير موجود.")

    data = await file.read()
    if len(data) == 0:
        raise AtharError(status_code=400, code="EMPTY_FILE", message_ar="الملف المرفوع فارغ.")
    if len(data) > settings.max_upload_bytes:
        raise AtharError(
            status_code=413,
            code="FILE_TOO_LARGE",
            message_ar="حجم الملف يتجاوز الحد الأقصى المسموح به (10 ميجابايت).",
        )
    if not data.startswith(b"%PDF-"):
        raise AtharError(
            status_code=400,
            code="INVALID_PDF_FORMAT",
            message_ar="الملف المرفوع ليس بصيغة PDF حقيقية صالحة.",
        )

    plan_id = uuid.uuid4()
    storage_key = LocalDiskStorageAdapter.build_student_plan_key(current_user.id, plan_id)
    await storage.save_bytes(storage_key, data)

    plan = UploadedPlan(
        id=plan_id,
        student_id=current_user.id,
        major_id=major_id,
        university_id=university_id,
        storage_key=storage_key,
        original_filename=(file.filename or "plan.pdf")[:255],
        file_hash_sha256=hashlib.sha256(data).hexdigest(),
        file_size_bytes=len(data),
        extraction_status="pending",
    )
    db.add(plan)
    await db.flush()
    job = await task_queue.create_job_record(db, job_type="extract_pdf", entity_id=plan.id)
    await db.commit()

    if sync_extract:
        await extract_plan_into_db(db, plan)
    else:
        task_queue.schedule_background(
            job_id=job.id,
            handler=lambda: run_pdf_extraction_job(plan.id),
        )

    return {
        "plan_id": str(plan.id),
        "job_id": str(job.id),
        "extraction_status": plan.extraction_status,
        "message_ar": "تم استلام ملف الخطة بنجاح وجارٍ استخراج المقررات.",
    }


@router.get("", response_model=list[UploadedPlanOut])
async def list_my_plans(
    current_user: User = Depends(require_student),
    db: AsyncSession = Depends(get_db),
):
    stmt = (
        select(UploadedPlan)
        .options(selectinload(UploadedPlan.extracted_courses))
        .where(UploadedPlan.student_id == current_user.id)
        .order_by(UploadedPlan.created_at.desc())
    )
    return list((await db.execute(stmt)).scalars().all())


@router.get("/{plan_id}", response_model=UploadedPlanOut)
async def get_my_plan(
    plan_id: uuid.UUID,
    current_user: User = Depends(require_student),
    db: AsyncSession = Depends(get_db),
):
    stmt = (
        select(UploadedPlan)
        .options(selectinload(UploadedPlan.extracted_courses))
        .where(UploadedPlan.id == plan_id, UploadedPlan.student_id == current_user.id)
    )
    plan = (await db.execute(stmt)).scalar_one_or_none()
    if not plan:
        raise AtharError(
            status_code=404,
            code="PLAN_NOT_FOUND",
            message_ar="الخطة المطلوبة غير موجودة.",
        )
    return plan


@router.patch("/{plan_id}/extracted-courses", response_model=UploadedPlanOut)
async def verify_and_update_extracted_courses(
    plan_id: uuid.UUID,
    payload: VerifyExtractedCoursesRequest,
    current_user: User = Depends(require_student),
    db: AsyncSession = Depends(get_db),
):
    stmt = (
        select(UploadedPlan)
        .options(selectinload(UploadedPlan.extracted_courses))
        .where(UploadedPlan.id == plan_id, UploadedPlan.student_id == current_user.id)
    )
    plan = (await db.execute(stmt)).scalar_one_or_none()
    if not plan:
        raise AtharError(status_code=404, code="PLAN_NOT_FOUND", message_ar="الخطة غير موجودة.")

    existing_by_id = {ec.id: ec for ec in plan.extracted_courses}
    for item in payload.courses:
        if item.action == "delete":
            if item.id and item.id in existing_by_id:
                await db.delete(existing_by_id[item.id])
            continue

        if item.id and item.id in existing_by_id:
            ec = existing_by_id[item.id]
            changed = (
                ec.raw_code != item.raw_code
                or ec.raw_title != item.raw_title
                or ec.raw_credits != item.raw_credits
                or ec.raw_status != item.raw_status
            )
            ec.raw_code = item.raw_code.strip().upper() if item.raw_code else None
            ec.raw_title = item.raw_title.strip()
            ec.raw_credits = item.raw_credits
            ec.raw_status = item.raw_status
            if changed:
                ec.student_edited = True
            ec.student_verified = payload.approve_all
        else:
            db.add(
                ExtractedCourse(
                    uploaded_plan_id=plan.id,
                    raw_code=item.raw_code.strip().upper() if item.raw_code else None,
                    raw_title=item.raw_title.strip(),
                    raw_credits=item.raw_credits,
                    raw_status=item.raw_status,
                    source_page=item.source_page,
                    source_snippet=item.source_snippet,
                    snippet_verified_in_pdf=False,
                    extraction_confidence=Decimal("1.000"),
                    student_verified=payload.approve_all,
                    student_edited=True,
                )
            )

    if plan.extraction_status in ("scanned_unsupported", "pending"):
        plan.extraction_status = "extracted"
    await db.commit()

    refreshed = (
        await db.execute(
            select(UploadedPlan)
            .options(selectinload(UploadedPlan.extracted_courses))
            .where(UploadedPlan.id == plan_id)
        )
    ).scalar_one()
    return refreshed


@router.delete("/{plan_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_my_plan(
    plan_id: uuid.UUID,
    current_user: User = Depends(require_student),
    db: AsyncSession = Depends(get_db),
):
    stmt = select(UploadedPlan).where(
        UploadedPlan.id == plan_id, UploadedPlan.student_id == current_user.id
    )
    plan = (await db.execute(stmt)).scalar_one_or_none()
    if not plan:
        raise AtharError(status_code=404, code="PLAN_NOT_FOUND", message_ar="الخطة غير موجودة.")

    await storage.delete(plan.storage_key)
    await db.delete(plan)
    await db.commit()
