import uuid

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    ForeignKey,
    String,
    Text,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class Skill(Base):
    __tablename__ = "skills"
    __table_args__ = (
        CheckConstraint(
            "category IN ('core_computing','software','networking','security','data','cloud','professional')",
            name="ck_skill_category",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    slug: Mapped[str] = mapped_column(String(100), unique=True, nullable=False, index=True)
    name_ar: Mapped[str] = mapped_column(String(200), nullable=False)
    name_en: Mapped[str] = mapped_column(String(200), nullable=False)
    normalized_name: Mapped[str] = mapped_column(String(200), nullable=False, index=True)
    category: Mapped[str] = mapped_column(String(40), nullable=False)
    description_ar: Mapped[str] = mapped_column(Text, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)


class CourseSkillMapping(Base):
    __tablename__ = "course_skill_mappings"
    __table_args__ = (
        UniqueConstraint("course_id", "skill_id", name="uq_course_skill"),
        CheckConstraint(
            "curriculum_coverage_type IN ('theoretical_only', 'practical_only', 'both')",
            name="ck_csm_coverage_type",
        ),
        CheckConstraint(
            "coverage_depth IN ('introductory', 'intermediate', 'advanced')",
            name="ck_csm_coverage_depth",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    course_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("courses.id", ondelete="CASCADE"), nullable=False
    )
    skill_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("skills.id", ondelete="RESTRICT"), nullable=False
    )
    curriculum_coverage_type: Mapped[str] = mapped_column(String(25), nullable=False)
    coverage_depth: Mapped[str] = mapped_column(String(20), nullable=False)
    evidence_note: Mapped[str] = mapped_column(Text, nullable=False)


class OutcomeSkillMapping(Base):
    __tablename__ = "outcome_skill_mappings"
    __table_args__ = (UniqueConstraint("learning_outcome_id", "skill_id", name="uq_outcome_skill"),)

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    learning_outcome_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("learning_outcomes.id", ondelete="CASCADE"), nullable=False
    )
    skill_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("skills.id", ondelete="RESTRICT"), nullable=False
    )


class CareerPath(Base):
    __tablename__ = "career_paths"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    major_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("majors.id", ondelete="RESTRICT"), nullable=False
    )
    slug: Mapped[str] = mapped_column(String(100), unique=True, nullable=False, index=True)
    title_ar: Mapped[str] = mapped_column(String(200), nullable=False)
    title_en: Mapped[str] = mapped_column(String(200), nullable=False)
    normalized_name: Mapped[str] = mapped_column(String(200), nullable=False, index=True)
    description_ar: Mapped[str] = mapped_column(Text, nullable=False)
    is_demo: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    path_skills: Mapped[list["CareerPathSkill"]] = relationship(
        back_populates="career_path", cascade="all, delete-orphan"
    )


class CareerPathSkill(Base):
    __tablename__ = "career_path_skills"
    __table_args__ = (
        UniqueConstraint("career_path_id", "skill_id", name="uq_path_skill"),
        CheckConstraint("priority IN ('core', 'preferred')", name="ck_cps_priority"),
        CheckConstraint(
            "required_rubric_level IN ('awareness', 'applied', 'proficient')",
            name="ck_cps_rubric",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    career_path_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("career_paths.id", ondelete="CASCADE"), nullable=False
    )
    skill_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("skills.id", ondelete="RESTRICT"), nullable=False
    )
    priority: Mapped[str] = mapped_column(String(20), nullable=False, default="core")
    requires_practical_mastery: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    required_rubric_level: Mapped[str] = mapped_column(String(25), nullable=False, default="applied")

    career_path: Mapped["CareerPath"] = relationship(back_populates="path_skills")
    skill: Mapped["Skill"] = relationship()


class PracticalRubricCriterion(Base):
    __tablename__ = "practical_rubric_criteria"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    skill_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("skills.id", ondelete="RESTRICT"), nullable=False
    )
    title_ar: Mapped[str] = mapped_column(String(200), nullable=False)
    criterion_description_ar: Mapped[str] = mapped_column(Text, nullable=False)
    minimum_passing_evidence: Mapped[str] = mapped_column(Text, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)


class LearningResource(Base):
    __tablename__ = "learning_resources"
    __table_args__ = (
        CheckConstraint(
            "resource_type IN ('course', 'lab', 'project', 'book', 'certification')",
            name="ck_lr_type",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    title_ar: Mapped[str] = mapped_column(String(250), nullable=False)
    url: Mapped[str] = mapped_column(String(1000), nullable=False)
    provider: Mapped[str] = mapped_column(String(150), nullable=False)
    resource_type: Mapped[str] = mapped_column(String(30), nullable=False)
    language: Mapped[str] = mapped_column(String(10), nullable=False, default="ar")
    is_free: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)


class SkillResource(Base):
    __tablename__ = "skill_resources"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    skill_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("skills.id", ondelete="CASCADE"), nullable=False
    )
    learning_resource_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("learning_resources.id", ondelete="CASCADE"), nullable=False
    )
    addresses_theoretical: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    addresses_practical: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
