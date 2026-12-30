"""Topic Explorer, Beginner Concept Simplifier, and AI Study Recommendations service."""

from __future__ import annotations

from auth.database import DatabaseManager
from models.study_schemas import (
    BeginnerExplanationResponse,
    StudyRecommendationsResponse,
    TopicExplorerResponse,
)
from services.document_service import DocumentService
from services.embedding_service import EmbeddingService
from services.llm_service import LLMService, llm_service
from services.study_context_helper import (
    STUDY_GROUNDING_SYSTEM_RULE,
    gather_study_context,
)
from services.vector_store import ChromaVectorStore


class TopicExplorerService:
    """Extracts key document topics, beginner explanations, and study suggestions."""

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

    def explore_topics(
        self,
        *,
        user_id: int,
        document_id: int,
    ) -> TopicExplorerResponse:
        """Identify key topics, descriptions, relevant pages, and related concepts."""
        bundle = gather_study_context(
            user_id=user_id,
            document_id=document_id,
            scope_label="Topic Map",
            database=self.db,
            store=self.store,
            embeddings=self.embeddings,
            docs_service=self.docs_service,
        )

        prompt = (
            f"Analyze the document passages from '{bundle.document.original_filename}' and "
            "extract 5 to 8 important study topics.\n"
            "For each topic include `topic_name`, concise `description`, `relevant_pages` (integers "
            "matching the passage pages), and `related_concepts`.\n\n"
            f"SOURCE PASSAGES:\n{bundle.passages_text}"
        )

        res = self.ai.generate_structured(
            prompt=prompt,
            response_schema=TopicExplorerResponse,
            system_instruction=STUDY_GROUNDING_SYSTEM_RULE,
            temperature=0.25,
            validation_retries=2,
        )
        return res.model_copy(update={"document_name": bundle.document.original_filename})

    def explain_like_beginner(
        self,
        *,
        user_id: int,
        document_id: int,
        concept: str,
    ) -> BeginnerExplanationResponse:
        """Explain a selected concept in simple language with everyday examples."""
        cleaned_concept = (concept or "").strip()
        if not cleaned_concept:
            raise ValueError("Please enter a concept or topic to simplify.")

        bundle = gather_study_context(
            user_id=user_id,
            document_id=document_id,
            topic_query=cleaned_concept,
            top_k=6,
            database=self.db,
            store=self.store,
            embeddings=self.embeddings,
            docs_service=self.docs_service,
        )

        prompt = (
            f"Explain the concept '{cleaned_concept}' as if teaching a complete beginner, "
            f"grounded in '{bundle.document.original_filename}'.\n"
            "Include:\n"
            "- `simple_explanation`: plain, jargon-free explanation.\n"
            "- `everyday_example`: a relatable real-world analogy.\n"
            "- `step_by_step`: 3 to 5 clear sequential steps.\n"
            "- `technical_terms`: key vocabulary from the passages explained simply.\n"
            "- `source_pages`: exact supporting page numbers.\n\n"
            f"SOURCE PASSAGES:\n{bundle.passages_text}"
        )

        res = self.ai.generate_structured(
            prompt=prompt,
            response_schema=BeginnerExplanationResponse,
            system_instruction=STUDY_GROUNDING_SYSTEM_RULE,
            temperature=0.3,
            validation_retries=2,
        )
        return res.model_copy(
            update={
                "concept": cleaned_concept,
                "source_pages": sorted(set(res.source_pages or bundle.page_numbers)),
            }
        )

    def generate_study_recommendations(
        self,
        *,
        user_id: int,
        document_id: int,
    ) -> StudyRecommendationsResponse:
        """Generate clearly-labeled AI study suggestions based on document content."""
        bundle = gather_study_context(
            user_id=user_id,
            document_id=document_id,
            scope_label="Study Recommendations",
            database=self.db,
            store=self.store,
            embeddings=self.embeddings,
            docs_service=self.docs_service,
        )

        prompt = (
            f"Based on '{bundle.document.original_filename}', suggest practical study recommendations.\n"
            "Provide:\n"
            "- `topics_to_review`: 3-5 core topics worth reviewing.\n"
            "- `concepts_needing_attention`: 3-5 nuanced or high-detail concepts students commonly miss.\n"
            "- `recommended_practice_questions`: 3-5 self-check prompts.\n"
            "Do NOT claim to know the student's actual past grades or weaknesses.\n\n"
            f"SOURCE PASSAGES:\n{bundle.passages_text}"
        )

        res = self.ai.generate_structured(
            prompt=prompt,
            response_schema=StudyRecommendationsResponse,
            system_instruction=STUDY_GROUNDING_SYSTEM_RULE,
            temperature=0.3,
            validation_retries=2,
        )
        return res.model_copy(update={"document_name": bundle.document.original_filename})


topic_explorer_service = TopicExplorerService()
