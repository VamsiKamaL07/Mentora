"""AI MCQ Generator & Interactive Quiz Evaluation Service."""

from __future__ import annotations

from typing import Optional

from auth.database import DatabaseManager
from models.quiz_schemas import (
    DifficultyLevel,
    MCQQuizSet,
    QuestionReviewItem,
    QuizResultSummary,
)
from services.document_service import DocumentService
from services.embedding_service import EmbeddingService
from services.llm_service import LLMService, llm_service
from services.study_context_helper import (
    STUDY_GROUNDING_SYSTEM_RULE,
    gather_study_context,
)
from services.vector_store import ChromaVectorStore


class MCQService:
    """Generates Pydantic-validated MCQs grounded in student PDFs and scores quizzes."""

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

    def generate_mcqs(
        self,
        *,
        user_id: int,
        document_id: int,
        num_questions: int = 5,
        difficulty: DifficultyLevel = DifficultyLevel.MEDIUM,
        topic_query: str = "",
        start_page: Optional[int] = None,
        end_page: Optional[int] = None,
        scope_label: str = "Full Document",
    ) -> MCQQuizSet:
        """Generate validated MCQs with 4 distinct options, explanation, and page citations."""
        if num_questions <= 0 or num_questions > 20:
            raise ValueError("Number of questions must be between 1 and 20.")

        bundle = gather_study_context(
            user_id=user_id,
            document_id=document_id,
            topic_query=topic_query,
            start_page=start_page,
            end_page=end_page,
            scope_label=scope_label,
            top_k=max(8, num_questions),
            database=self.db,
            store=self.store,
            embeddings=self.embeddings,
            docs_service=self.docs_service,
        )

        prompt = (
            f"Generate exactly {num_questions} multiple-choice questions at {difficulty.value} difficulty "
            f"from the following study material.\n"
            f"DOCUMENT: {bundle.document.original_filename}\n"
            f"SCOPE: {bundle.scope_label}\n\n"
            "STRICT RULES:\n"
            "1. Every question must be directly grounded in the provided passages.\n"
            "2. Each question MUST have exactly 4 distinct, non-empty options.\n"
            "3. `correct_option_index` must be 0, 1, 2, or 3.\n"
            "4. Include a clear educational `explanation` and the `document_name` and `page_number`.\n\n"
            f"SOURCE PASSAGES:\n{bundle.passages_text}"
        )

        quiz = self.ai.generate_structured(
            prompt=prompt,
            response_schema=MCQQuizSet,
            system_instruction=STUDY_GROUNDING_SYSTEM_RULE,
            temperature=0.25,
            max_output_tokens=6000,
            validation_retries=2,
        )

        normalized_questions = [
            q.model_copy(update={"document_name": bundle.document.original_filename})
            for q in quiz.questions[:num_questions]
        ]
        return quiz.model_copy(
            update={
                "document_name": bundle.document.original_filename,
                "topic_or_scope": bundle.scope_label,
                "difficulty": difficulty,
                "questions": normalized_questions,
            }
        )


def evaluate_quiz(
    quiz: MCQQuizSet, user_answers: dict[int, int]
) -> QuizResultSummary:
    """Score an interactive quiz attempt and produce detailed review items."""
    total = len(quiz.questions)
    correct_count = 0
    unanswered_count = 0
    reviews: list[QuestionReviewItem] = []

    for idx, q in enumerate(quiz.questions):
        selected = user_answers.get(idx)
        if selected is None:
            unanswered_count += 1
        is_correct = selected is not None and int(selected) == q.correct_option_index
        if is_correct:
            correct_count += 1

        reviews.append(
            QuestionReviewItem(
                index=idx + 1,
                question=q.question,
                options=list(q.options),
                selected_index=selected,
                correct_index=q.correct_option_index,
                is_correct=is_correct,
                explanation=q.explanation,
                document_name=q.document_name,
                page_number=q.page_number,
            )
        )

    incorrect_count = total - correct_count
    score_pct = round((correct_count / total) * 100, 1) if total > 0 else 0.0
    return QuizResultSummary(
        total_questions=total,
        correct_answers=correct_count,
        incorrect_answers=incorrect_count,
        unanswered_count=unanswered_count,
        score_percentage=score_pct,
        reviews=reviews,
    )


mcq_service = MCQService()
