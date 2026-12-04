from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.modules.ai.schemas import (
    AIAdviceResponse,
    AIChatRequest,
    AIExplainStudyPlanRequest,
    AILearningRoadmapRequest,
    AISkillGapRequest,
    AIStatusResponse,
    AIStudyAdviceRequest,
)
from app.modules.ai.service import ai_service
from app.modules.auth.dependencies import get_current_user, require_student
from app.modules.auth.models import User

router = APIRouter(prefix="/ai", tags=["ai-advisor"])


@router.get("/status", response_model=AIStatusResponse)
async def get_ai_status(_current_user: User = Depends(get_current_user)):
    return ai_service.get_status()


@router.post("/chat", response_model=AIAdviceResponse)
async def ai_chat(
    payload: AIChatRequest,
    current_user: User = Depends(require_student),
    db: AsyncSession = Depends(get_db),
):
    return await ai_service.chat(db, current_user=current_user, req=payload)


@router.post("/study-advice", response_model=AIAdviceResponse)
async def ai_study_advice(
    payload: AIStudyAdviceRequest,
    current_user: User = Depends(require_student),
    db: AsyncSession = Depends(get_db),
):
    return await ai_service.study_advice(db, current_user=current_user, req=payload)


@router.post("/skill-gap-analysis", response_model=AIAdviceResponse)
async def ai_skill_gap_analysis(
    payload: AISkillGapRequest,
    current_user: User = Depends(require_student),
    db: AsyncSession = Depends(get_db),
):
    return await ai_service.skill_gap_analysis(db, current_user=current_user, req=payload)


@router.post("/learning-roadmap", response_model=AIAdviceResponse)
async def ai_learning_roadmap(
    payload: AILearningRoadmapRequest,
    current_user: User = Depends(require_student),
    db: AsyncSession = Depends(get_db),
):
    return await ai_service.learning_roadmap(db, current_user=current_user, req=payload)


@router.post("/explain-study-plan", response_model=AIAdviceResponse)
async def ai_explain_study_plan(
    payload: AIExplainStudyPlanRequest,
    current_user: User = Depends(require_student),
    db: AsyncSession = Depends(get_db),
):
    return await ai_service.explain_study_plan(db, current_user=current_user, req=payload)
