"""Pydantic schemas for Summaries, Revision Notes, Flashcards, and Topic Explorer."""

from __future__ import annotations

from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field


class SummaryStyle(str, Enum):
    """Supported summary styles for Smart Summaries."""

    QUICK_OVERVIEW = "Quick Overview"
    DETAILED = "Detailed Summary"
    EXAM_ORIENTED = "Exam-Oriented Summary"
    BEGINNER_FRIENDLY = "Beginner-Friendly Explanation"


class SummaryLength(str, Enum):
    """Target length presets for Smart Summaries."""

    SHORT = "Short"
    MEDIUM = "Medium"
    COMPREHENSIVE = "Comprehensive"


class DefinitionItem(BaseModel):
    """A key academic term and its grounded definition."""

    term: str = Field(..., min_length=1)
    definition: str = Field(..., min_length=1)


class SummaryResponse(BaseModel):
    """Structured chapter or document summary grounded in source passages."""

    document_name: str
    scope_label: str
    style: SummaryStyle = SummaryStyle.DETAILED
    chapter_overview: str = Field(..., min_length=10)
    main_concepts: list[str] = Field(default_factory=list)
    important_definitions: list[DefinitionItem] = Field(default_factory=list)
    key_points: list[str] = Field(default_factory=list)
    examples: list[str] = Field(default_factory=list)
    formulas: list[str] = Field(default_factory=list)
    final_takeaway: str = Field(..., min_length=5)
    source_pages: list[int] = Field(default_factory=list)


class ComparisonRow(BaseModel):
    """Side-by-side distinction between two related study concepts."""

    concept_a: str
    concept_b: str
    difference: str


class RevisionNotesResponse(BaseModel):
    """Concise, high-yield quick revision notes."""

    document_name: str
    scope_label: str
    important_definitions: list[DefinitionItem] = Field(default_factory=list)
    key_concepts: list[str] = Field(default_factory=list)
    important_formulas: list[str] = Field(default_factory=list)
    short_explanations: list[str] = Field(default_factory=list)
    concept_differences: list[ComparisonRow] = Field(default_factory=list)
    key_points_to_remember: list[str] = Field(default_factory=list)
    last_minute_checklist: list[str] = Field(default_factory=list)
    source_pages: list[int] = Field(default_factory=list)


class BeginnerExplanationResponse(BaseModel):
    """Explain Like I'm a Beginner simplified concept breakdown."""

    concept: str
    simple_explanation: str
    everyday_example: str
    step_by_step: list[str] = Field(default_factory=list)
    technical_terms: list[DefinitionItem] = Field(default_factory=list)
    source_pages: list[int] = Field(default_factory=list)


class TopicItem(BaseModel):
    """An identified topic inside an uploaded academic document."""

    topic_name: str = Field(..., min_length=1)
    description: str = Field(..., min_length=5)
    relevant_pages: list[int] = Field(default_factory=list)
    related_concepts: list[str] = Field(default_factory=list)


class TopicExplorerResponse(BaseModel):
    """Structured map of important topics extracted from a document."""

    document_name: str
    topics: list[TopicItem] = Field(default_factory=list)


class FlashcardItem(BaseModel):
    """Single front/back study flashcard with optional page reference."""

    front: str = Field(..., min_length=3)
    back: str = Field(..., min_length=3)
    page_number: Optional[int] = Field(default=None, ge=1)


class FlashcardDeckResponse(BaseModel):
    """Deck of flashcards grounded in a study document."""

    document_name: str
    topic_or_scope: str
    cards: list[FlashcardItem] = Field(default_factory=list)


class StudyRecommendationsResponse(BaseModel):
    """AI-generated study suggestions (explicitly labeled as suggestions)."""

    document_name: str
    topics_to_review: list[str] = Field(default_factory=list)
    concepts_needing_attention: list[str] = Field(default_factory=list)
    recommended_practice_questions: list[str] = Field(default_factory=list)
    disclaimer: str = (
        "AI-generated study suggestions based on your document's structure and key concepts "
        "(not measured test performance)."
    )
