# Mentora

**Learn smarter. Remember longer.**

Mentora is an AI-powered personal study assistant built to help students turn academic PDFs into an interactive, citation-grounded learning workspace.

---

## Development Milestones

### Day 1 — Foundation, Cinematic Welcome & Authentication
- **Cinematic 3D Book-Opening Welcome Screen**: Pure CSS 3D hardcover book animation on warm ivory (`#FAF7F0`), sequential page turns, golden lighting, floating dust particles, `prefers-reduced-motion` support, and accessible **Skip intro** / **Start Learning** controls.
- **Warm Ivory & Mocha Design System**: Custom theme palette (`#FAF7F0`, `#F0E8DA`, `#8B654A`, `#38291F`, `#B68B65`, `#FFFFFF`, `#E5D8C7`), custom SVG logo (`assets/logo.svg`), and responsive layout.
- **Local Authentication & Session Guard**: Signup and login backed by SQLite + SQLAlchemy 2.0 with salted `bcrypt` password hashing, duplicate email prevention, show/hide password toggles, Remember Me, Forgot Password guidance, profile editing, and session-guarded routing.

### Day 2 — Smart PDF Processing, Document Intelligence & RAG Infrastructure
- **PDF Validation & Page-Preserving Extraction (`services/pdf_processor.py`)**: Validates `%PDF-` signatures, file size limits, encryption, corruption, and scanned/no-text PDFs (reporting clearly when OCR is unavailable); extracts cleaned text page by page with PyMuPDF; prevents per-user duplicates via SHA-256 hash.
- **Intelligent Page-Aware Chunking (`services/text_splitter.py`)**: LangChain `RecursiveCharacterTextSplitter` (`CHUNK_SIZE=1000`, `CHUNK_OVERLAP=150`) retaining `document_id`, `user_id`, `document_name`, `page_number`, `chunk_index`, and `source` metadata.
- **Local Embeddings & Persistent ChromaDB (`services/embedding_service.py`, `services/vector_store.py`)**: Cached `sentence-transformers/all-MiniLM-L6-v2` embeddings persisted to `data/vector_store/` with strict `user_id` isolation and atomic deletion across ChromaDB, filesystem (`data/uploads/`), and SQLite.
- **Upgraded My Library (`pages/library.py`)**: Drag-and-drop upload, stage progress, real KPI metrics, search/filter/sort, Document Details with page-numbered previews, and confirmation delete.

### Day 3 — Gemini AI Integration & Ask Mentora RAG Chatbot
- **Google Gen AI Integration (`services/llm_service.py`)**: Built on the official `google-genai` SDK (`gemini-2.5-flash` configurable via `GEMINI_MODEL`), supporting text generation, Pydantic-validated structured JSON outputs, bounded retries on transient rate limits/5xx errors, and user-safe error messages.
- **RAG Pipeline & Prompt Safety (`services/rag_service.py`, `services/conversation_service.py`)**:
  - Retrieves relevant chunks from ChromaDB scoped strictly to the authenticated user and selected documents (all uploaded PDFs or specific selected PDFs).
  - Treats `<SOURCE_PASSAGE>` blocks as untrusted data to block prompt injection embedded inside PDFs, never invents page citations, and honestly reports when uploaded materials lack coverage.
  - Supports follow-up query expansion + bounded SQLite-persisted conversation history (`CHAT_HISTORY_LIMIT`, strictly isolated per user).
- **Ask Mentora Interface (`pages/chat.py`)**: User & AI message bubbles, 3 chat modes (**Learn Mode**, **Exam Mode**, **Quick Answer Mode**), 5 working suggested prompts, document scope selector, expandable **Sources used** citations (`Document — Page X`), and clear conversation action.

### Day 4 — AI Study Ecosystem & Interactive Learning Tools
- **Smart Summaries (`services/summary_service.py`, `pages/summaries.py`)**: 4 summary styles (**Quick Overview**, **Detailed Summary**, **Exam-Oriented Summary**, **Beginner-Friendly Explanation**), 3 length presets, TOC/page-range detection, copyable Markdown view, and `.md`/`.txt` downloads.
- **AI MCQ Generator & Interactive Quiz (`services/mcq_service.py`, `pages/mcq_practice.py`)**: Generates 5, 10, or 15 MCQs (Easy/Medium/Hard) validated via Pydantic (`MCQQuestion` enforces 4 distinct options, valid single answer index, explanation, and source reference). Includes a one-question-at-a-time quiz runner with navigation, hidden answers until submission, scoring, and full answer review.
- **Exam Preparation (`services/exam_question_service.py`, `pages/exam_preparation.py`)**: Generates Short-answer, Long-answer, Conceptual, Definition-based, and Application-based preparation questions with difficulty selection, answer outlines, source citations, Markdown export, and clear AI practice disclaimer.
- **Quick Revision Notes (`services/revision_service.py`, `pages/revision.py`)**: Concise definitions, key concepts, supported formulas, concept comparison tables, and interactive last-minute checklists with copy and `.md`/`.txt` downloads.
- **Flashcards & Topic Explorer (`services/flashcard_service.py`, `services/topic_explorer_service.py`, `pages/flashcards.py`, `pages/topic_explorer.py`)**: Interactive front/back flip flashcards, document Topic Explorer, **Explain Like I'm a Beginner** concept simplifier, and AI-generated Study Recommendations.

---

## AI & RAG System Architecture

```mermaid
flowchart TB
    User["Authenticated Student"] --> UI["Streamlit Pages (Ask Mentora & Study Tools)"]
    UI --> Scope["Document & Section Scope (SQLite Ownership Check)"]
    Scope --> Retriever["Semantic Retriever (all-MiniLM-L6-v2 + ChromaDB)"]
    UI --> Conv["Conversation Service (SQLite, Per-User History)"]
    Retriever --> Context["Grounded Context Builder (<SOURCE_PASSAGE> Delimiters)"]
    Conv --> Context
    Context --> Gemini["LLMService (google-genai SDK, Retries & Pydantic Validation)"]
    Gemini --> Output["Grounded Answer / Summary / MCQs / Exam Prep / Revision Notes"]
    Retriever --> Citations["Verified Page Citations (Document Name + Page Number)"]
    Citations --> Output
```

---

## Project Structure

```text
Mentora/
├── .streamlit/config.toml
├── app.py
├── requirements.txt
├── .env.example
├── .gitignore
├── README.md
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
└── tests/
    ├── test_app_flows.py
    ├── test_authentication.py
    ├── test_database.py
    ├── test_pdf_processor.py
    ├── test_text_splitter.py
    ├── test_embeddings.py
    ├── test_vector_store.py
    ├── test_document_service.py
    ├── test_retrieval.py
    ├── test_llm_service.py
    ├── test_rag_chatbot.py
    └── test_study_tools.py
```

---

## Installation & Configuration

```powershell
# 1. Clone and activate virtual environment
git clone https://github.com/VamsiKamaL07/Mentora.git
cd Mentora
python -m venv .venv
.\.venv\Scripts\Activate.ps1

# 2. Install dependencies
pip install -r requirements.txt

# 3. Configure environment variables
Copy-Item .env.example .env
```

Set your Gemini API key inside `.env` (never commit `.env` to Git):
```env
GEMINI_API_KEY=your_actual_gemini_api_key
GEMINI_MODEL=gemini-2.5-flash
RAG_TOP_K=5
CHAT_HISTORY_LIMIT=8
MAX_CONTEXT_CHARS=12000
```

## Running the Application & Tests

```powershell
# Run Mentora
streamlit run app.py

# Run complete automated test suite
pytest -v
```

---

## GitHub Repository

- **Repository:** [https://github.com/VamsiKamaL07/Mentora](https://github.com/VamsiKamaL07/Mentora)
- **Owner:** VamsiKamaL07 (`vamsikamalc@gmail.com`)
