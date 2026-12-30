"""Reproducible RAG retrieval & grounding evaluation script for Mentora Day 5."""

from __future__ import annotations

import json
import tempfile
from dataclasses import dataclass
from pathlib import Path
from types import SimpleNamespace

import fitz

from auth.authentication import LocalSQLiteAuthService
from auth.database import DatabaseManager
from models.ai_schemas import ChatMode
from services.conversation_service import ConversationService
from services.document_service import DocumentService
from services.embedding_service import EmbeddingService
from services.llm_service import LLMService
from services.rag_service import RAGService
from services.retrieval_service import retrieve_relevant_chunks
from services.vector_store import ChromaVectorStore


@dataclass(frozen=True)
class EvalCase:
    query: str
    expected_doc: str | None
    expected_page: int | None
    should_be_grounded: bool


def _pdf_bytes(pages: list[str], title: str) -> bytes:
    doc = fitz.open()
    doc.set_metadata({"title": title})
    for text in pages:
        page = doc.new_page()
        page.insert_text((72, 72), text, fontsize=11)
    raw = doc.tobytes()
    doc.close()
    return raw


EVAL_CASES: tuple[EvalCase, ...] = (
    EvalCase("What principle does a stack follow?", "Data_Structures.pdf", 1, True),
    EvalCase("How does a queue process elements?", "Data_Structures.pdf", 2, True),
    EvalCase("What is the worst-case time complexity of binary search?", "Data_Structures.pdf", 3, True),
    EvalCase("What is a B+ Tree used for in databases?", "Database_Systems.pdf", 1, True),
    EvalCase("Explain the ACID properties of database transactions.", "Database_Systems.pdf", 2, True),
    EvalCase("What is Third Normal Form (3NF) in normalization?", "Database_Systems.pdf", 3, True),
    EvalCase("Which operations are Push and Pop?", "Data_Structures.pdf", 1, True),
    EvalCase("What does Atomicity guarantee during a crash?", "Database_Systems.pdf", 2, True),
    EvalCase("What is the boiling point of liquid helium in Kelvin?", None, None, False),
    EvalCase("Who won the 2022 FIFA World Cup final?", None, None, False),
)


def run_evaluation(work_dir: Path | None = None) -> dict:
    """Execute retrieval + grounding evaluation on temporary isolated storage."""
    if work_dir is not None:
        return _run_evaluation_in_dir(work_dir)

    tmp_root = Path(tempfile.mkdtemp(prefix="mentora_eval_"))
    try:
        return _run_evaluation_in_dir(tmp_root)
    finally:
        import shutil

        shutil.rmtree(tmp_root, ignore_errors=True)


def _run_evaluation_in_dir(tmp_path: Path) -> dict:
    db = DatabaseManager(f"sqlite:///{(tmp_path / 'eval.db').as_posix()}")
    db.init_db()
    auth = LocalSQLiteAuthService(database=db)
    store = ChromaVectorStore(
        persist_directory=tmp_path / "chroma",
        collection_name="eval_mentora",
    )
    embeddings = EmbeddingService()
    docs = DocumentService(
        database=db,
        store=store,
        embeddings=embeddings,
        uploads_dir=tmp_path / "uploads",
        chunk_size=1000,
        chunk_overlap=150,
    )
    conv = ConversationService(database=db)
    llm = LLMService(
        api_key="eval-mock-key",
        client_factory=lambda _k: SimpleNamespace(
            models=SimpleNamespace(
                generate_content=lambda **_kw: SimpleNamespace(
                    text="Grounded answer derived from retrieved passages."
                )
            )
        ),
        retry_delays=(),
    )
    rag = RAGService(
        database=db,
        store=store,
        embeddings=embeddings,
        docs_service=docs,
        conv_service=conv,
        ai_service=llm,
    )

    user = auth.register_user(
        "Eval Student", "eval@mentora.edu", "StudyPass2026", "StudyPass2026", True
    ).user
    assert user is not None

    ds_pdf = _pdf_bytes(
        [
            "Chapter 1: Stacks. A stack is a linear data structure following Last In, First Out (LIFO). Push inserts at the top and Pop removes the top element.",
            "Chapter 2: Queues. A queue follows First In, First Out (FIFO) ordering with enqueue at the rear and dequeue at the front.",
            "Chapter 3: Binary Search. Binary search works on sorted arrays by halving the interval and runs in O(log n) worst-case time complexity.",
        ],
        title="Data Structures",
    )
    dbms_pdf = _pdf_bytes(
        [
            "Indexing with B+ Trees. Database engines use balanced B+ Trees to accelerate range queries and ordered disk lookups.",
            "Transaction Management. ACID properties guarantee Atomicity (all-or-nothing execution even on crash), Consistency, Isolation, and Durability.",
            "Normalization and 3NF. Third Normal Form (3NF) eliminates transitive functional dependencies of non-prime attributes on candidate keys.",
        ],
        title="Database Systems",
    )

    docs.ingest_pdf(user_id=user.id, filename="Data_Structures.pdf", file_bytes=ds_pdf)
    docs.ingest_pdf(user_id=user.id, filename="Database_Systems.pdf", file_bytes=dbms_pdf)

    answerable_total = 0
    doc_hits = 0
    page_hits = 0
    unsupported_total = 0
    unsupported_rejected = 0
    details = []

    for case in EVAL_CASES:
        chunks = retrieve_relevant_chunks(
            query=case.query,
            user_id=user.id,
            top_k=3,
            database=db,
            store=store,
            embeddings=embeddings,
        )
        rag_res = rag.ask_question(
            user_id=user.id,
            question=case.query,
            chat_mode=ChatMode.QUICK,
            persist_messages=False,
        )

        top_sim = chunks[0].similarity_score if chunks else 0.0
        if case.should_be_grounded:
            answerable_total += 1
            got_doc = any(c.document_name == case.expected_doc for c in rag_res.citations)
            got_page = any(
                c.document_name == case.expected_doc and c.page_number == case.expected_page
                for c in rag_res.citations
            )
            if got_doc:
                doc_hits += 1
            if got_page:
                page_hits += 1
            details.append(
                {
                    "query": case.query,
                    "expected": f"{case.expected_doc} p.{case.expected_page}",
                    "top_similarity": top_sim,
                    "doc_hit": got_doc,
                    "page_hit": got_page,
                    "grounded": rag_res.is_grounded,
                }
            )
        else:
            unsupported_total += 1
            rejected = not rag_res.is_grounded and len(rag_res.citations) == 0
            if rejected:
                unsupported_rejected += 1
            details.append(
                {
                    "query": case.query,
                    "expected": "REJECT (unsupported)",
                    "top_similarity": top_sim,
                    "rejected": rejected,
                    "grounded": rag_res.is_grounded,
                }
            )

    return {
        "total_cases": len(EVAL_CASES),
        "answerable_cases": answerable_total,
        "document_hit_count": doc_hits,
        "page_citation_hit_count": page_hits,
        "unsupported_cases": unsupported_total,
        "unsupported_rejected_count": unsupported_rejected,
        "details": details,
    }


if __name__ == "__main__":
    report = run_evaluation()
    print(json.dumps(report, indent=2))
