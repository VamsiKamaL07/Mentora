"""AI Flashcard Generator service grounded in student PDFs."""

from __future__ import annotations

from typing import Optional

from auth.database import DatabaseManager
from models.study_schemas import FlashcardDeckResponse
from services.document_service import DocumentService
from services.embedding_service import EmbeddingService
from services.llm_service import LLMService, llm_service
from services.study_context_helper import (
    STUDY_GROUNDING_SYSTEM_RULE,
    gather_study_context,
)
from services.vector_store import ChromaVectorStore


class FlashcardService:
    """Generates front/back active-recall flashcards from uploaded documents."""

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

    def generate_flashcards(
        self,
        *,
        user_id: int,
        document_id: int,
        num_cards: int = 8,
        topic_query: str = "",
        start_page: Optional[int] = None,
        end_page: Optional[int] = None,
        scope_label: str = "Full Document",
    ) -> FlashcardDeckResponse:
        """Generate a validated deck of flashcards grounded in the selected PDF."""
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
            f"Generate {num_cards} concise study flashcards from the passages below.\n"
            f"DOCUMENT: {bundle.document.original_filename}\n"
            f"SCOPE: {bundle.scope_label}\n\n"
            "RULES:\n"
            "- `front` should be a crisp question, term, or concept prompt.\n"
            "- `back` should be a clear, accurate answer grounded in the passages.\n"
            "- Include `page_number` whenever identifiable.\n\n"
            f"SOURCE PASSAGES:\n{bundle.passages_text}"
        )

        deck = self.ai.generate_structured(
            prompt=prompt,
            response_schema=FlashcardDeckResponse,
            system_instruction=STUDY_GROUNDING_SYSTEM_RULE,
            temperature=0.25,
            validation_retries=2,
        )
        return deck.model_copy(
            update={
                "document_name": bundle.document.original_filename,
                "topic_or_scope": bundle.scope_label,
                "cards": deck.cards[:num_cards],
            }
        )


flashcard_service = FlashcardService()
