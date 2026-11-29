from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel
from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.normalization import normalize_course_code, normalize_text
from app.db.session import get_db
from app.modules.catalog.models import Course, Major
from app.modules.skills_careers.models import CareerPath, Skill

router = APIRouter(prefix="/search", tags=["search"])


class SearchResultItem(BaseModel):
    entity_type: str
    id: str
    slug_or_code: str
    title_ar: str
    title_en: str | None
    subtitle_ar: str | None
    score: float


class SearchResponse(BaseModel):
    query: str
    total: int
    items: list[SearchResultItem]


def _score_match(norm_q: str, norm_target: str, code_q: str = "", norm_code: str = "") -> float:
    if code_q and norm_code and code_q == norm_code:
        return 1.0
    if norm_q == norm_target:
        return 0.98
    if norm_target.startswith(norm_q):
        return 0.9
    if code_q and norm_code and code_q in norm_code:
        return 0.85
    if norm_q in norm_target:
        return 0.75
    return 0.5


@router.get("", response_model=SearchResponse)
async def unified_search(
    q: str = Query(min_length=1, max_length=120),
    types: str = Query(default="majors,courses,skills,career_paths"),
    limit: int = Query(default=20, ge=1, le=50),
    db: AsyncSession = Depends(get_db),
):
    norm_q = normalize_text(q)
    code_q = normalize_course_code(q)
    allowed_types = {t.strip() for t in types.split(",") if t.strip()}
    results: list[SearchResultItem] = []

    if "majors" in allowed_types and norm_q:
        stmt = select(Major).where(
            Major.is_active.is_(True),
            Major.normalized_name.contains(norm_q),
        )
        for m in (await db.execute(stmt)).scalars().all():
            results.append(
                SearchResultItem(
                    entity_type="major",
                    id=str(m.id),
                    slug_or_code=m.slug,
                    title_ar=m.name_ar,
                    title_en=m.name_en,
                    subtitle_ar=m.description_ar[:120],
                    score=_score_match(norm_q, m.normalized_name),
                )
            )

    if "courses" in allowed_types and (norm_q or code_q):
        conds = []
        if norm_q:
            conds.append(Course.normalized_title.contains(norm_q))
        if code_q:
            conds.append(Course.normalized_code.contains(code_q))
        stmt = select(Course).where(or_(*conds))
        for c in (await db.execute(stmt)).scalars().all():
            results.append(
                SearchResultItem(
                    entity_type="course",
                    id=str(c.id),
                    slug_or_code=c.code,
                    title_ar=c.title_ar,
                    title_en=c.title_en,
                    subtitle_ar=f"{c.code} — {c.credit_hours} ساعات معتمدة",
                    score=_score_match(norm_q, c.normalized_title, code_q, c.normalized_code),
                )
            )

    if "skills" in allowed_types and norm_q:
        stmt = select(Skill).where(
            Skill.is_active.is_(True),
            Skill.normalized_name.contains(norm_q),
        )
        for s in (await db.execute(stmt)).scalars().all():
            results.append(
                SearchResultItem(
                    entity_type="skill",
                    id=str(s.id),
                    slug_or_code=s.slug,
                    title_ar=s.name_ar,
                    title_en=s.name_en,
                    subtitle_ar=s.description_ar[:120],
                    score=_score_match(norm_q, s.normalized_name),
                )
            )

    if "career_paths" in allowed_types and norm_q:
        stmt = select(CareerPath).where(
            CareerPath.is_active.is_(True),
            CareerPath.normalized_name.contains(norm_q),
        )
        for cp in (await db.execute(stmt)).scalars().all():
            results.append(
                SearchResultItem(
                    entity_type="career_path",
                    id=str(cp.id),
                    slug_or_code=cp.slug,
                    title_ar=cp.title_ar,
                    title_en=cp.title_en,
                    subtitle_ar=cp.description_ar[:120],
                    score=_score_match(norm_q, cp.normalized_name),
                )
            )

    results.sort(key=lambda item: item.score, reverse=True)
    limited = results[:limit]
    return SearchResponse(query=q, total=len(results), items=limited)
