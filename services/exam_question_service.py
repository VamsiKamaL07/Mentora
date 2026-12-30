"""AI Examination Preparation Question Generator."""

from __future__ import annotations

from typing import Optional

from auth.database import DatabaseManager
from models.quiz_schemas import (
    ExamDifficulty,
    ExamQuestionCategory,
    ExamQuestionSet,
)
from services.document_service import DocumentService
from services.embedding_service import EmbeddingService
from services.llm_service import LLMService, llm_service
from services.study_context_helper import (
    STUDY_GROUNDING_SYSTEM_RULE,
    gather_study_context,
)
from services.vector_store import ChromaVectorStore


class ExamQuestionService:
    """Generates categorized, document-grounded practice examination questions."""

    def __init__(
        self,
        *,
        ai_service: LLMService | None = None,
        database: DatabaseManager | None = None,
        store: ChromaVectorStore | None = None,
        embeddings: EmbeddingService | None = None,
        docs_service: DocumentService | None = None,
    ) -> None:
        self.ai = ai_service or llm_service
        self.db = database
        self.store = store
        self.embeddings = embeddings
        self.docs_service = docs_service

    def generate_exam_questions(
        self,
        *,
        user_id: int,
        document_id: int,
        categories: list[ExamQuestionCategory] | None = None,
        difficulty: ExamDifficulty = ExamDifficulty.MIXED,
        num_questions: int = 8,
        topic_query: str = "",
        start_page: Optional[int] = None,
        end_page: Optional[int] = None,
        scope_label: str = "Full Document",
    ) -> ExamQuestionSet:
        """Generate structured practice exam questions with answer outlines and citations."""
        selected_cats = categories or list(ExamQuestionCategory)
        cat_labels = ", ".join(c.value for c in selected_cats)

        bundle = gather_study_context(
            user_id=user_id,
            document_id=document_id,
            topic_query=topic_query,
            start_page=start_page,
            end_page=end_page,
            scope_label=scope_label,
            top_k=10,
            database=self.db,
            store=self.store,
            embeddings=self.embeddings,
            docs_service=self.docs_service,
        )

        prompt = (
            f"Generate {num_questions} AI practice examination preparation questions "
            f"from the study passages below.\n"
            f"DOCUMENT: {bundle.document.original_filename}\n"
            f"SCOPE: {bundle.scope_label}\n"
            f"CATEGORIES TO INCLUDE: {cat_labels}\n"
            f"DIFFICULTY: {difficulty.value}\n\n"
            "RULES:\n"
            "- Include `question`, `question_type` (one of the requested categories), "
            "`difficulty`, `topic`, `answer_outline` (2-5 concise key points), "
            "`document_name`, and `page_number`.\n"
            "- Never claim these questions are guaranteed to appear on an official exam.\n\n"
            f"SOURCE PASSAGES:\n{bundle.passages_text}"
        )

        result = self.ai.generate_structured(
            prompt=prompt,
            response_schema=ExamQuestionSet,
            system_instruction=STUDY_GROUNDING_SYSTEM_RULE,
            temperature=0.25,
            max_output_tokens=5000,
            validation_retries=2,
        )
        normalized = [
            q.model_copy(update={"document_name": bundle.document.original_filename})
            for q in result.questions
        ]
        return result.model_copy(
            update={
                "document_name": bundle.document.original_filename,
                "questions": normalized,
            }
        )


def format_exam_questions_markdown(exam_set: ExamQuestionSet) -> str:
    """Format practice exam questions and answer outlines as downloadable Markdown."""
    lines = [
        f"# Exam Preparation Questions — {exam_set.document_name}",
        f"> *{exam_set.disclaimer}*",
        "",
    ]
    for idx, item in enumerate(exam_set.questions, start=1):
        page_ref = f", Page {item.page_number}" if item.page_number else ""
        lines.extend(
            [
                f"### Q{idx}. {item.question}",
                f"**Type:** {item.question_type.value} | **Difficulty:** {item.difficulty} | "
                f"**Topic:** {item.topic} | **Source:** {item.document_name}{page_ref}",
                "",
                "**Key Answer Outline:**",
            ]
        )
        lines.extend(f"- {pt}" for pt in item.answer_outline)
        lines.append("")
    return "\n".join(lines).strip()


exam_question_service = ExamQuestionService()
