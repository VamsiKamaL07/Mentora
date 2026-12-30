"""Tests for Day 4 study services: Summaries, MCQs, Quiz Scoring, Exam Prep, Revision, Flashcards, Topic Explorer."""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

import fitz
import pytest
from pydantic import ValidationError

from auth.authentication import LocalSQLiteAuthService
from auth.database import DatabaseManager
from models.quiz_schemas import (
    DifficultyLevel,
    ExamDifficulty,
    ExamQuestionCategory,
    ExamQuestionItem,
    ExamQuestionSet,
    MCQQuestion,
    MCQQuizSet,
)
from models.study_schemas import (
    BeginnerExplanationResponse,
    ComparisonRow,
    DefinitionItem,
    FlashcardDeckResponse,
    FlashcardItem,
    RevisionNotesResponse,
    StudyRecommendationsResponse,
    SummaryLength,
    SummaryResponse,
    SummaryStyle,
    TopicExplorerResponse,
    TopicItem,
)
from services.document_service import DocumentService
from services.embedding_service import EmbeddingService
from services.exam_question_service import (
    ExamQuestionService,
    format_exam_questions_markdown,
)
from services.flashcard_service import FlashcardService
from services.llm_service import LLMService
from services.mcq_service import MCQService, evaluate_quiz
from services.revision_service import (
    RevisionService,
    format_revision_markdown,
    format_revision_text,
)
from services.study_context_helper import StudyContextError
from services.summary_service import (
    SummaryService,
    format_summary_markdown,
    format_summary_text,
)
from services.topic_explorer_service import TopicExplorerService
from services.vector_store import ChromaVectorStore


def _make_pdf(pages: list[str]) -> bytes:
    doc = fitz.open()
    for text in pages:
        page = doc.new_page()
        page.insert_text((72, 72), text, fontsize=11)
    raw = doc.tobytes()
    doc.close()
    return raw


def _schema_aware_mock_llm() -> LLMService:
    """Return an LLMService backed by a schema-aware fake Gemini client."""

    class _FakeModels:
        def generate_content(self, **kwargs):
            schema = kwargs["config"].response_schema
            if schema is SummaryResponse:
                obj = SummaryResponse(
                    document_name="Algo.pdf",
                    scope_label="Full Document",
                    style=SummaryStyle.DETAILED,
                    chapter_overview="Covers binary search and sorting complexity.",
                    main_concepts=["Binary Search", "Merge Sort"],
                    important_definitions=[
                        DefinitionItem(
                            term="Binary Search",
                            definition="Divides a sorted array in half each step.",
                        )
                    ],
                    key_points=["Runs in O(log n) worst-case time."],
                    examples=["Searching a sorted list of 16 items takes <= 4 steps."],
                    formulas=["T(n) = T(n/2) + O(1)"],
                    final_takeaway="Divide-and-conquer drastically reduces search time.",
                    source_pages=[1, 2],
                )
            elif schema is MCQQuizSet:
                questions = [
                    MCQQuestion(
                        question=f"Sample question {i + 1} on binary search complexity?",
                        options=["O(1)", "O(log n)", "O(n)", "O(n^2)"],
                        correct_option_index=1,
                        explanation="Halving the search interval gives logarithmic steps.",
                        document_name="Algo.pdf",
                        page_number=1,
                    )
                    for i in range(5)
                ]
                obj = MCQQuizSet(
                    document_name="Algo.pdf",
                    topic_or_scope="Full Document",
                    difficulty=DifficultyLevel.MEDIUM,
                    questions=questions,
                )
            elif schema is ExamQuestionSet:
                obj = ExamQuestionSet(
                    document_name="Algo.pdf",
                    questions=[
                        ExamQuestionItem(
                            question="Explain why binary search requires sorted input.",
                            question_type=ExamQuestionCategory.SHORT_ANSWER,
                            difficulty="Easy",
                            topic="Binary Search",
                            answer_outline=[
                                "Comparison with middle element discards half the array.",
                                "Unsorted data breaks the ordering invariant.",
                            ],
                            document_name="Algo.pdf",
                            page_number=1,
                        ),
                        ExamQuestionItem(
                            question="Derive the recurrence relation and time complexity of Merge Sort.",
                            question_type=ExamQuestionCategory.LONG_ANSWER,
                            difficulty="Difficult",
                            topic="Merge Sort",
                            answer_outline=[
                                "T(n) = 2T(n/2) + cn",
                                "Recursion tree depth is log2(n) with O(n) merge work per level.",
                            ],
                            document_name="Algo.pdf",
                            page_number=2,
                        ),
                    ],
                )
            elif schema is RevisionNotesResponse:
                obj = RevisionNotesResponse(
                    document_name="Algo.pdf",
                    scope_label="Full Document",
                    important_definitions=[
                        DefinitionItem(
                            term="Divide & Conquer",
                            definition="Break a problem into subproblems, solve, and combine.",
                        )
                    ],
                    key_concepts=["Binary Search", "Merge Sort"],
                    important_formulas=["T(n) = 2T(n/2) + O(n)"],
                    short_explanations=["Binary search halves the range per comparison."],
                    concept_differences=[
                        ComparisonRow(
                            concept_a="Linear Search",
                            concept_b="Binary Search",
                            difference="O(n) on unsorted vs O(log n) on sorted input.",
                        )
                    ],
                    key_points_to_remember=["Always verify array sortedness first."],
                    last_minute_checklist=["Review recurrence relations"],
                    source_pages=[1, 2],
                )
            elif schema is FlashcardDeckResponse:
                obj = FlashcardDeckResponse(
                    document_name="Algo.pdf",
                    topic_or_scope="Full Document",
                    cards=[
                        FlashcardItem(
                            front="What is the time complexity of Binary Search?",
                            back="O(log n) on sorted arrays.",
                            page_number=1,
                        ),
                        FlashcardItem(
                            front="What paradigm does Merge Sort use?",
                            back="Divide and Conquer.",
                            page_number=2,
                        ),
                    ],
                )
            elif schema is TopicExplorerResponse:
                obj = TopicExplorerResponse(
                    document_name="Algo.pdf",
                    topics=[
                        TopicItem(
                            topic_name="Binary Search",
                            description="Logarithmic search on sorted arrays.",
                            relevant_pages=[1],
                            related_concepts=["Divide and Conquer", "Sorted Arrays"],
                        )
                    ],
                )
            elif schema is BeginnerExplanationResponse:
                obj = BeginnerExplanationResponse(
                    concept="Binary Search",
                    simple_explanation="Look in the middle and throw away the wrong half.",
                    everyday_example="Looking up a name in a paper dictionary by opening the middle.",
                    step_by_step=["Find middle", "Compare", "Repeat on remaining half"],
                    technical_terms=[
                        DefinitionItem(term="Logarithmic", definition="Grows very slowly as input doubles.")
                    ],
                    source_pages=[1],
                )
            elif schema is StudyRecommendationsResponse:
                obj = StudyRecommendationsResponse(
                    document_name="Algo.pdf",
                    topics_to_review=["Binary Search invariants"],
                    concepts_needing_attention=["Recurrence solving"],
                    recommended_practice_questions=["Trace binary search on 7 elements."],
                )
            else:
                raise AssertionError(f"Unhandled schema in test: {schema}")
            return SimpleNamespace(text=obj.model_dump_json())

    return LLMService(
        api_key="test-key",
        client_factory=lambda _k: SimpleNamespace(models=_FakeModels()),
        retry_delays=(),
    )


@pytest.fixture()
def study_env(tmp_path: Path):
    db = DatabaseManager(f"sqlite:///{(tmp_path / 'study.db').as_posix()}")
    db.init_db()
    auth = LocalSQLiteAuthService(database=db)
    store = ChromaVectorStore(
        persist_directory=tmp_path / "chroma",
        collection_name="test_study_tools",
    )
    embeddings = EmbeddingService()
    docs = DocumentService(
        database=db,
        store=store,
        embeddings=embeddings,
        uploads_dir=tmp_path / "uploads",
    )
    llm = _schema_aware_mock_llm()

    u1 = auth.register_user("Alice", "alice@uni.edu", "StudyPass1", "StudyPass1", True).user
    u2 = auth.register_user("Bob", "bob@uni.edu", "StudyPass1", "StudyPass1", True).user
    assert u1 is not None and u2 is not None

    pdf = _make_pdf(
        [
            "Page 1: Binary search runs in O(log n) time on sorted arrays.",
            "Page 2: Merge sort follows divide and conquer with recurrence T(n) = 2T(n/2) + O(n).",
        ]
    )
    ing = docs.ingest_pdf(user_id=u1.id, filename="Algo.pdf", file_bytes=pdf)
    assert ing.success and ing.document is not None

    return db, store, embeddings, docs, llm, u1.id, u2.id, ing.document.id


def test_mcq_validation_rejects_duplicate_and_malformed_options() -> None:
    with pytest.raises(ValidationError):
        MCQQuestion(
            question="Valid question text?",
            options=["Same", "same", "Option C", "Option D"],
            correct_option_index=0,
            explanation="Explanation here.",
            document_name="Algo.pdf",
        )

    with pytest.raises(ValidationError):
        MCQQuestion(
            question="Valid question text?",
            options=["A", "B", "C"],
            correct_option_index=0,
            explanation="Explanation here.",
            document_name="Algo.pdf",
        )

    with pytest.raises(ValidationError):
        MCQQuestion(
            question="Valid question text?",
            options=["A", "B", "C", "D"],
            correct_option_index=4,
            explanation="Explanation here.",
            document_name="Algo.pdf",
        )


def test_summaries_mcqs_exam_revision_flashcards_topics_and_isolation(study_env) -> None:
    db, store, embeddings, docs, llm, user_a, user_b, doc_id = study_env

    # 1. Summaries + Markdown/TXT export
    sum_svc = SummaryService(
        ai_service=llm, database=db, store=store, embeddings=embeddings, docs_service=docs
    )
    for style in (
        SummaryStyle.QUICK_OVERVIEW,
        SummaryStyle.DETAILED,
        SummaryStyle.EXAM_ORIENTED,
    ):
        s_res = sum_svc.generate_summary(
            user_id=user_a,
            document_id=doc_id,
            style=style,
            length=SummaryLength.MEDIUM,
        )
        assert s_res.document_name == "Algo.pdf"
        assert s_res.style == style
        assert "Binary Search" in format_summary_markdown(s_res)
        assert "Binary Search" in format_summary_text(s_res)

    # 2. MCQs + Interactive Quiz Scoring
    mcq_svc = MCQService(
        ai_service=llm, database=db, store=store, embeddings=embeddings, docs_service=docs
    )
    quiz = mcq_svc.generate_mcqs(
        user_id=user_a,
        document_id=doc_id,
        num_questions=5,
        difficulty=DifficultyLevel.MEDIUM,
    )
    assert len(quiz.questions) == 5
    score_res = evaluate_quiz(quiz, {0: 1, 1: 1, 2: 0, 3: 1})
    assert score_res.total_questions == 5
    assert score_res.correct_answers == 3
    assert score_res.incorrect_answers == 2
    assert score_res.unanswered_count == 1
    assert score_res.score_percentage == 60.0

    # 3. Exam Preparation + Disclaimer
    exam_svc = ExamQuestionService(
        ai_service=llm, database=db, store=store, embeddings=embeddings, docs_service=docs
    )
    exam_set = exam_svc.generate_exam_questions(
        user_id=user_a,
        document_id=doc_id,
        categories=[
            ExamQuestionCategory.SHORT_ANSWER,
            ExamQuestionCategory.LONG_ANSWER,
        ],
        difficulty=ExamDifficulty.MIXED,
    )
    assert len(exam_set.questions) == 2
    assert "not guaranteed" in exam_set.disclaimer.lower()
    assert "Merge Sort" in format_exam_questions_markdown(exam_set)

    # 4. Revision Notes + Markdown/TXT Export
    rev_svc = RevisionService(
        ai_service=llm, database=db, store=store, embeddings=embeddings, docs_service=docs
    )
    rev = rev_svc.generate_revision_notes(user_id=user_a, document_id=doc_id)
    rev_md = format_revision_markdown(rev)
    rev_txt = format_revision_text(rev)
    assert "| Concept A | Concept B |" in rev_md
    assert "- [ ] Review recurrence relations" in rev_md
    assert "Divide & Conquer" in rev_txt

    # 5. Flashcards & Topic Explorer & Beginner & Recommendations
    fc_svc = FlashcardService(
        ai_service=llm, database=db, store=store, embeddings=embeddings, docs_service=docs
    )
    deck = fc_svc.generate_flashcards(user_id=user_a, document_id=doc_id, num_cards=2)
    assert len(deck.cards) == 2

    exp_svc = TopicExplorerService(
        ai_service=llm, database=db, store=store, embeddings=embeddings, docs_service=docs
    )
    topics = exp_svc.explore_topics(user_id=user_a, document_id=doc_id)
    assert topics.topics[0].topic_name == "Binary Search"
    beginner = exp_svc.explain_like_beginner(
        user_id=user_a, document_id=doc_id, concept="Binary Search"
    )
    assert "dictionary" in beginner.everyday_example.lower()
    recs = exp_svc.generate_study_recommendations(user_id=user_a, document_id=doc_id)
    assert "not measured test performance" in recs.disclaimer.lower()

    # 6. User B isolation enforced across all study tools
    with pytest.raises(StudyContextError):
        sum_svc.generate_summary(user_id=user_b, document_id=doc_id)
    with pytest.raises(StudyContextError):
        mcq_svc.generate_mcqs(user_id=user_b, document_id=doc_id)
    with pytest.raises(StudyContextError):
        exam_svc.generate_exam_questions(user_id=user_b, document_id=doc_id)
    with pytest.raises(StudyContextError):
        rev_svc.generate_revision_notes(user_id=user_b, document_id=doc_id)
