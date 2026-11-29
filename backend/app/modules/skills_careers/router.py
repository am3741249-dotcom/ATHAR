import uuid

from fastapi import APIRouter, Depends, status
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.exceptions import AtharError
from app.db.session import get_db
from app.modules.skills_careers.models import (
    CareerPath,
    CareerPathSkill,
    PracticalRubricCriterion,
    Skill,
)

router = APIRouter(tags=["skills-and-careers"])


class RubricOut(BaseModel):
    id: uuid.UUID
    skill_id: uuid.UUID
    title_ar: str
    criterion_description_ar: str
    minimum_passing_evidence: str


class CareerPathSkillOut(BaseModel):
    skill_id: uuid.UUID
    slug: str
    name_ar: str
    name_en: str
    category: str
    priority: str
    requires_practical_mastery: bool
    required_rubric_level: str


class CareerPathDetailOut(BaseModel):
    id: uuid.UUID
    major_id: uuid.UUID
    slug: str
    title_ar: str
    title_en: str
    description_ar: str
    is_demo: bool
    skills: list[CareerPathSkillOut]
    rubric_criteria: list[RubricOut]


@router.get("/career-paths")
async def list_career_paths(db: AsyncSession = Depends(get_db)):
    rows = (
        await db.execute(select(CareerPath).where(CareerPath.is_active.is_(True)))
    ).scalars().all()
    return [
        {
            "id": cp.id,
            "major_id": cp.major_id,
            "slug": cp.slug,
            "title_ar": cp.title_ar,
            "title_en": cp.title_en,
            "description_ar": cp.description_ar,
            "is_demo": cp.is_demo,
        }
        for cp in rows
    ]


@router.get("/career-paths/{slug}", response_model=CareerPathDetailOut)
async def get_career_path_detail(slug: str, db: AsyncSession = Depends(get_db)):
    stmt = (
        select(CareerPath)
        .options(selectinload(CareerPath.path_skills).selectinload(CareerPathSkill.skill))
        .where(CareerPath.slug == slug, CareerPath.is_active.is_(True))
    )
    cp = (await db.execute(stmt)).scalar_one_or_none()
    if not cp:
        raise AtharError(
            status_code=status.HTTP_404_NOT_FOUND,
            code="CAREER_PATH_NOT_FOUND",
            message_ar="المسار المهني غير موجود.",
        )

    skill_ids = [ps.skill_id for ps in cp.path_skills]
    rubrics: list[PracticalRubricCriterion] = []
    if skill_ids:
        rubrics = list(
            (
                await db.execute(
                    select(PracticalRubricCriterion).where(
                        PracticalRubricCriterion.skill_id.in_(skill_ids),
                        PracticalRubricCriterion.is_active.is_(True),
                    )
                )
            )
            .scalars()
            .all()
        )

    return CareerPathDetailOut(
        id=cp.id,
        major_id=cp.major_id,
        slug=cp.slug,
        title_ar=cp.title_ar,
        title_en=cp.title_en,
        description_ar=cp.description_ar,
        is_demo=cp.is_demo,
        skills=[
            CareerPathSkillOut(
                skill_id=ps.skill.id,
                slug=ps.skill.slug,
                name_ar=ps.skill.name_ar,
                name_en=ps.skill.name_en,
                category=ps.skill.category,
                priority=ps.priority,
                requires_practical_mastery=ps.requires_practical_mastery,
                required_rubric_level=ps.required_rubric_level,
            )
            for ps in cp.path_skills
        ],
        rubric_criteria=[
            RubricOut(
                id=r.id,
                skill_id=r.skill_id,
                title_ar=r.title_ar,
                criterion_description_ar=r.criterion_description_ar,
                minimum_passing_evidence=r.minimum_passing_evidence,
            )
            for r in rubrics
        ],
    )


@router.get("/skills")
async def list_skills(db: AsyncSession = Depends(get_db)):
    skills = (
        await db.execute(select(Skill).where(Skill.is_active.is_(True)).order_by(Skill.name_ar))
    ).scalars().all()
    rubrics = (
        await db.execute(select(PracticalRubricCriterion).where(PracticalRubricCriterion.is_active.is_(True)))
    ).scalars().all()
    rubric_by_skill: dict[uuid.UUID, list[dict]] = {}
    for r in rubrics:
        rubric_by_skill.setdefault(r.skill_id, []).append(
            {
                "id": r.id,
                "title_ar": r.title_ar,
                "criterion_description_ar": r.criterion_description_ar,
                "minimum_passing_evidence": r.minimum_passing_evidence,
            }
        )
    return [
        {
            "id": s.id,
            "slug": s.slug,
            "name_ar": s.name_ar,
            "name_en": s.name_en,
            "category": s.category,
            "description_ar": s.description_ar,
            "rubrics": rubric_by_skill.get(s.id, []),
        }
        for s in skills
    ]
