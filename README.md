# Mentora

**Learn smarter. Remember longer.**

Mentora is an AI-powered personal study assistant and PDF chatbot built to help students turn lengthy academic documents into an interactive, citation-grounded learning workspace.

---

## Project Overview

University and high-school students spend hours reading dense textbooks, lecture slides, and research papers without a fast way to ask targeted questions, verify exact page references, or actively test retention. **Mentora** solves this by combining local PDF document intelligence (PyMuPDF, LangChain text splitters, Hugging Face Sentence Transformers, and persistent ChromaDB) with Google Gemini (`google-genai`) to deliver grounded Q&A, smart summaries, interactive MCQ quizzes, exam preparation questions, revision notes, flip flashcards, and topic exploration inside a warm, distraction-free interface.

### Problem Statement
- Studying long academic PDFs passively makes it hard to locate key definitions, formulas, and explanations quickly.
- Generic AI chatbots lack access to a student's own course materials, cannot cite exact pages, and risk fabricating answers.
- Students often jump between separate tools for reading, summarizing, note-taking, and self-testing.

### Project Objectives
- Provide an approachable, visually calm web workspace tailored for extended academic study.
- Protect user data with local authentication (`SQLite` + `bcrypt`), strict per-user document ownership, and isolated conversation histories.
- Build an accurate, persistent PDF ingestion and semantic retrieval pipeline that preserves page numbers end to end.
- Ground all AI answers and study tools in retrieved document passages, with explicit source citations and honest handling when materials lack information.

### Proposed Solution
Mentora pairs a local Retrieval-Augmented Generation (RAG) engine with structured Gemini AI synthesis:
1. Uploaded PDFs are validated, extracted page by page via PyMuPDF, split into page-tagged chunks, embedded locally with `all-MiniLM-L6-v2`, and persisted in ChromaDB scoped by `user_id`.
2. Student questions and study-tool requests retrieve relevant passages from ChromaDB, enforce a minimum similarity threshold on targeted queries, defend against prompt injection inside PDFs, and synthesize grounded answers or Pydantic-validated study artifacts via Gemini.

---

## Main Features Implemented

- **Cinematic Welcome & Authentication (Day 1)**:
  - Pure CSS 3D hardcover book-opening splash screen (`assets/animations.css`) with golden glow, floating dust particles, `prefers-reduced-motion` support, and accessible **Skip intro** / **Start Learning** controls.
  - Local SQLite + SQLAlchemy 2.0 signup/login with salted `bcrypt` hashing, live show/hide password toggles, Remember Me, Forgot Password guidance, profile editing, settings, and session-guarded routing.
- **Dashboard & Dismissible Onboarding (Days 1 & 5)**:
  - Personalized time-of-day greeting, real-time SQLite library counters, quick actions, recently uploaded PDFs, and a dismissible 3-step getting-started onboarding card persisted per user.
- **Smart PDF Library & Document Intelligence (Day 2)**:
  - Drag-and-drop PDF upload validating `%PDF-` magic headers, size limits (`MAX_UPLOAD_SIZE_MB`), encryption, corruption, and image-only/scanned PDFs (reporting clearly when OCR is unavailable).
  - SHA-256 duplicate prevention per user, multi-stage progress indicator, KPI cards, search/filter/sort, page-numbered text previews, and atomic deletion across ChromaDB, filesystem, and SQLite.
- **Ask Mentora — Grounded RAG Chatbot (Day 3)**:
  - Document scope selector (all uploaded PDFs or specific PDFs), 3 pedagogical chat modes (**Learn Mode**, **Exam Mode**, **Quick Answer Mode**), 5 working suggested questions, follow-up context expansion, SQLite-persisted per-user conversation history, minimum similarity filtering, and expandable **Sources used** page citations.
- **AI Study Ecosystem (Day 4)**:
  - **Smart Summaries**: 4 styles (*Quick Overview*, *Detailed Summary*, *Exam-Oriented Summary*, *Beginner-Friendly Explanation*), 3 lengths, chapter/page-range detection, copyable Markdown view, `.md`/`.txt` downloads.
  - **MCQ Generator & Interactive Quiz**: 5, 10, or 15 Pydantic-validated MCQs (4 distinct options, single answer, explanation, source reference) + one-question-at-a-time quiz runner with navigation, hidden answers until submission, scoring, review, and retake.
  - **Exam Preparation**: Short-answer, Long-answer, Conceptual, Definition-based, and Application-based preparation questions with answer outlines, source citations, Markdown export, and honest AI practice disclaimer.
  - **Quick Revision Notes**: Concise definitions, key concepts, supported formulas, concept comparison tables, and interactive checklists with copy and `.md`/`.txt` downloads.
  - **Flashcards & Topic Explorer**: Flip flashcards, document Topic Explorer, **Explain Like I'm a Beginner** concept simplifier, and AI-generated Study Recommendations.

---

## Technology Stack

| Layer | Technology | Role in Mentora |
| --- | --- | --- |
| **Language & UI** | Python 3.10+, Streamlit | Core application runtime, interactive UI, state & routing |
| **Styling & Visuals** | Custom CSS3, HTML5, SVG | Warm Ivory & Mocha theme, 3D book splash, SVG emblem |
| **PDF Extraction** | PyMuPDF (`pymupdf`) | PDF validation, TOC detection, page-by-page text extraction |
| **Text Chunking** | LangChain (`langchain-text-splitters`) | Page-preserving `RecursiveCharacterTextSplitter` |
| **Embeddings** | Hugging Face `sentence-transformers` (`all-MiniLM-L6-v2`) | Local 384-d normalized semantic embeddings |
| **Vector Store** | ChromaDB (`chromadb`) | Persistent cosine vector index with `user_id` metadata filters |
| **LLM Generation** | Google Gemini API (`google-genai`) | Grounded chat answers and structured study artifacts |
| **Database & ORM** | SQLite, SQLAlchemy 2.0 | Users, document metadata, and per-user chat persistence |
| **Validation & Security** | Pydantic v2, `bcrypt`, `python-dotenv` | Schema validation, password hashing, env-based secrets |
| **Testing** | `pytest`, `streamlit.testing.v1.AppTest` | Unit, integration, E2E UI, and RAG evaluation suites |

---

## Architecture & Workflows

### Overall System Architecture
```mermaid
flowchart TB
    Browser["Student Browser (Streamlit UI)"] --> Auth["Auth & Session Guard (SQLite + bcrypt)"]
    Browser --> Library["My Library (Upload, Search, Details, Delete)"]
    Browser --> StudyUI["Ask Mentora & Study Tools"]
    Library --> Ingest["PDFProcessor + TextSplitter + MiniLM Embeddings"]
    Ingest --> Chroma["Persistent ChromaDB (data/vector_store/)"]
    Ingest --> SQLite["SQLite Metadata (data/mentora.db)"]
    StudyUI --> Retriever["Semantic Retriever (User & Doc Scoped)"]
    Chroma --> Retriever
    SQLite --> Retriever
    StudyUI --> Conv["ConversationService (Per-User History)"]
    Retriever --> Prompt["Grounded Prompt Builder (<SOURCE_PASSAGE> Safety)"]
    Conv --> Prompt
    Prompt --> Gemini["LLMService (google-genai SDK + Pydantic Validation)"]
    Gemini --> StudyUI
```

### RAG Document Processing Workflow
```mermaid
flowchart LR
    PDF["PDF Upload"] --> Valid["Validate %PDF-, Size, Lock, SHA-256 Hash"]
    Valid --> Extract["Extract Cleaned Text Page-by-Page (PyMuPDF)"]
    Extract --> Chunk["Split Per Page (~1000 chars, 150 overlap)"]
    Chunk --> Embed["Batch Encode Local Embeddings (384-d)"]
    Embed --> Store["Upsert to ChromaDB + Save SQLite Metadata"]
```

### Student Interaction & Authentication Workflow
```mermaid
flowchart LR
    Splash["3D Book Welcome"] --> AuthGate["Login / Signup (bcrypt + SQLite)"]
    AuthGate --> Dash["Dashboard + Dismissible Onboarding"]
    Dash --> Lib["Upload & Index Study PDFs"]
    Lib --> Chat["Ask Mentora (RAG + Page Citations)"]
    Lib --> Tools["Summaries / MCQs / Exam Prep / Revision / Flashcards"]
```

---

## Project Folder Structure

```text
Mentora/
├── .streamlit/config.toml
├── app.py
├── requirements.txt
├── .env.example
├── .gitignore
├── README.md
├── Mentora_Project_Report.pdf
├── Mentora_Project_Presentation.pptx
├── screenshots/                     # Genuine captured UI screenshots
├── assets/
│   ├── animations.css
│   ├── logo.svg
│   └── styles.css
├── auth/
│   ├── authentication.py
│   ├── database.py
│   ├── models.py
│   └── security.py
├── core/
│   ├── config.py
│   └── session.py
├── models/
│   ├── ai_schemas.py
│   ├── quiz_schemas.py
│   └── study_schemas.py
├── services/
│   ├── pdf_processor.py
│   ├── text_splitter.py
│   ├── embedding_service.py
│   ├── vector_store.py
│   ├── document_service.py
│   ├── retrieval_service.py
│   ├── llm_service.py
│   ├── conversation_service.py
│   ├── rag_service.py
│   ├── study_context_helper.py
│   ├── summary_service.py
│   ├── mcq_service.py
│   ├── exam_question_service.py
│   ├── revision_service.py
│   ├── flashcard_service.py
│   └── topic_explorer_service.py
├── pages/
│   ├── welcome.py
│   ├── auth_pages.py
│   ├── components.py
│   ├── dashboard.py
│   ├── library.py
│   ├── chat.py
│   ├── summaries.py
│   ├── mcq_practice.py
│   ├── exam_preparation.py
│   ├── revision.py
│   ├── flashcards.py
│   ├── topic_explorer.py
│   ├── settings.py
│   └── profile.py
├── utils/
│   ├── helpers.py
│   ├── logger.py
│   └── validators.py
├── data/
│   └── .gitkeep                     # Local DB, uploads/, vector_store/ (gitignored)
└── tests/
    ├── evaluate_rag.py
    ├── test_app_flows.py
    ├── test_authentication.py
    ├── test_database.py
    ├── test_document_service.py
    ├── test_embeddings.py
    ├── test_llm_service.py
    ├── test_pdf_processor.py
    ├── test_rag_chatbot.py
    ├── test_rag_evaluation.py
    ├── test_retrieval.py
    ├── test_study_tools.py
    ├── test_text_splitter.py
    └── test_vector_store.py
```

---

## Installation & Environment Configuration

```powershell
# 1. Clone repository
git clone https://github.com/VamsiKamaL07/Mentora.git
cd Mentora

# 2. Create and activate virtual environment
python -m venv .venv
.\.venv\Scripts\Activate.ps1

# 3. Install dependencies
pip install -r requirements.txt

# 4. Configure environment variables
Copy-Item .env.example .env
```

Edit `.env` and supply your own Gemini API key (keep `.env` private; it is excluded in `.gitignore`):
```env
GEMINI_API_KEY=your_gemini_api_key_here
GEMINI_MODEL=gemini-3.5-flash-lite
RAG_TOP_K=5
RAG_MIN_SIMILARITY=0.18
CHAT_HISTORY_LIMIT=8
MAX_CONTEXT_CHARS=12000
LLM_TIMEOUT_MS=45000
```

## Running the Application & Tests

```powershell
# Launch Mentora
streamlit run app.py

# Run all 35 automated tests (uses isolated temp DBs/stores & mocked Gemini responses)
pytest -v

# Run reproducible 10-case RAG retrieval & grounding evaluation
python -m tests.evaluate_rag
```

### Measured RAG Evaluation Results (`tests/evaluate_rag.py`)
Evaluated locally against two multi-page test PDFs (`Data_Structures.pdf`, `Database_Systems.pdf`) using `sentence-transformers/all-MiniLM-L6-v2` and persistent ChromaDB (`RAG_MIN_SIMILARITY=0.18`):
- **Answerable queries:** 8 / 8 matched the expected source document and exact expected page number (top cosine similarity ranged from `0.4634` to `0.7197`).
- **Unsupported / out-of-scope queries:** 2 / 2 rejected below threshold (`0.1234` and `0.0307`) without calling Gemini or fabricating citations.

---

## Known Limitations & Future Enhancements

### Limitations
- **Local MVP Auth & Storage:** Designed for local/single-host deployment using SQLite and Streamlit `session_state`; not hardened as a multi-tenant cloud SaaS auth backend.
- **Scanned PDFs & Formats:** Image-only/scanned PDFs without embedded text and password-protected PDFs are rejected (OCR is not yet implemented), and non-PDF formats (`.docx`, `.pptx`) are not yet supported.
- **External AI Dependency:** Live answer, summary, MCQ, exam, revision, flashcard, and topic generation require a valid `GEMINI_API_KEY` and internet connectivity.

### Future Enhancements
- OCR pipeline (e.g., Tesseract or multimodal document parsing) for scanned notes.
- Support for `.docx`, `.pptx`, and markdown study uploads.
- Cloud object storage, managed PostgreSQL/vector hosting, and OAuth/SSO authentication.
- Voice-based study mode, spaced-repetition scheduling, and multilingual explanations.

---

## GitHub Repository

- **Repository:** [https://github.com/VamsiKamaL07/Mentora](https://github.com/VamsiKamaL07/Mentora)
- **Owner:** VamsiKamaL07 (`vamsikamalc@gmail.com`)
