"""Pydantic schemas for MCQ generation, interactive quiz scoring, and exam prep."""

from __future__ import annotations

from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field, field_validator, model_validator


class DifficultyLevel(str, Enum):
    """Difficulty tiers for generated MCQs."""

    EASY = "Easy"
    MEDIUM = "Medium"
    HARD = "Hard"


class ExamDifficulty(str, Enum):
    """Difficulty options for examination preparation questions."""

    EASY = "Easy"
    MEDIUM = "Medium"
    DIFFICULT = "Difficult"
    MIXED = "Mixed"


class ExamQuestionCategory(str, Enum):
    """Supported categories for practice examination questions."""

    SHORT_ANSWER = "Short-answer"
    LONG_ANSWER = "Long-answer"
    CONCEPTUAL = "Conceptual"
    DEFINITION = "Definition-based"
    APPLICATION = "Application-based"


class MCQQuestion(BaseModel):
    """Validated multiple-choice question grounded in a student's PDF."""

    question: str = Field(..., min_length=8)
    options: list[str] = Field(..., min_length=4, max_length=4)
    correct_option_index: int = Field(..., ge=0, le=3)
    explanation: str = Field(..., min_length=10)
    document_name: str = Field(..., min_length=1)
    page_number: Optional[int] = Field(default=None, ge=1)

    @field_validator("question", "explanation", "document_name")
    @classmethod
    def _strip_non_empty(cls, value: str) -> str:
        cleaned = (value or "").strip()
        if not cleaned:
            raise ValueError("Field cannot be empty.")
        return cleaned

    @field_validator("options")
    @classmethod
    def _validate_four_distinct_options(cls, value: list[str]) -> list[str]:
        cleaned = [(opt or "").strip() for opt in value]
        if len(cleaned) != 4 or any(not opt for opt in cleaned):
            raise ValueError("Exactly four non-empty answer options are required.")
        normalized = [opt.lower() for opt in cleaned]
        if len(set(normalized)) != 4:
            raise ValueError("All four MCQ options must be distinct.")
        return cleaned

    @property
    def correct_answer(self) -> str:
        """Return the text of the single correct option."""
        return self.options[self.correct_option_index]


class MCQQuizSet(BaseModel):
    """Validated collection of MCQs generated from study materials."""

    document_name: str = Field(..., min_length=1)
    topic_or_scope: str = Field(default="Full Document")
    difficulty: DifficultyLevel = DifficultyLevel.MEDIUM
    questions: list[MCQQuestion] = Field(..., min_length=1)


class QuestionReviewItem(BaseModel):
    """Per-question evaluation result after quiz submission."""

    index: int
    question: str
    options: list[str]
    selected_index: Optional[int]
    correct_index: int
    is_correct: bool
    explanation: str
    document_name: str
    page_number: Optional[int]


class QuizResultSummary(BaseModel):
    """Final interactive quiz score and question-by-question breakdown."""

    total_questions: int
    correct_answers: int
    incorrect_answers: int
    unanswered_count: int
    score_percentage: float
    reviews: list[QuestionReviewItem]


class ExamQuestionItem(BaseModel):
    """Validated practice examination question with source attribution."""

    question: str = Field(..., min_length=8)
    question_type: ExamQuestionCategory
    difficulty: str = Field(..., min_length=1)
    topic: str = Field(..., min_length=1)
    answer_outline: list[str] = Field(..., min_length=1)
    document_name: str = Field(..., min_length=1)
    page_number: Optional[int] = Field(default=None, ge=1)

    @model_validator(mode="after")
    def _clean_fields(self) -> "ExamQuestionItem":
        self.question = self.question.strip()
        self.topic = self.topic.strip()
        self.document_name = self.document_name.strip()
        self.answer_outline = [pt.strip() for pt in self.answer_outline if pt and pt.strip()]
        if not self.answer_outline:
            raise ValueError("Answer outline must contain at least one key point.")
        return self


class ExamQuestionSet(BaseModel):
    """Structured set of AI-generated examination preparation questions."""

    document_name: str
    questions: list[ExamQuestionItem] = Field(..., min_length=1)
    disclaimer: str = (
        "These are AI-generated practice preparation questions grounded in your uploaded "
        "study material. They are intended for revision and are not guaranteed to appear on an exam."
    )
