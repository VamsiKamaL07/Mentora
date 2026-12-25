# Mentora

**Learn smarter. Remember longer.**

Mentora is an AI-powered personal study assistant built to help students turn academic PDFs into an interactive, memorable learning workspace. Over a structured 5-day build, Mentora evolves from a polished student workspace into a full Retrieval-Augmented Generation (RAG) study companion capable of document Q&A, smart summaries, active-recall MCQs, exam preparation, and concise revision notes.

---

## Problem Statement

Students frequently juggle hundreds of pages of lecture slides, textbooks, and research PDFs across courses. Passive re-reading makes it difficult to locate exact explanations quickly, check comprehension before exams, or synthesize concise revision materials.

## Objectives

- Provide a calm, distraction-free study workspace tailored for long reading and learning sessions.
- Establish secure, modular local authentication and user profile persistence for MVP development.
- Build a reliable, user-isolated PDF ingestion pipeline (PyMuPDF extraction, page-aware LangChain chunking, local Sentence Transformers embeddings, and persistent ChromaDB storage).
- Prepare an accurate semantic retrieval layer ready for Day 3 Gemini-powered document conversations with page citations.

---

## Development Progress

### Completed — Day 1: Foundation, Welcome Experience & Authentication
- **Cinematic 3D Book-Opening Welcome Screen**: Pure CSS 3D hardcover book animation on warm ivory (`#FAF7F0`), sequential page turns, warm golden glow, floating dust particles, `prefers-reduced-motion` support, and accessible **Skip intro** / **Start Learning** controls.
- **Warm Ivory & Mocha Design System**: Custom stylesheet (`assets/styles.css`), custom SVG emblem (`assets/logo.svg`), and aligned `.streamlit/config.toml` light palette.
- **Authentication & Session Protection**: Login and Signup with salted `bcrypt` hashing in SQLite (`SQLAlchemy 2.0`), duplicate email prevention, show/hide password toggles, Remember Me, Forgot Password guidance, and session-guarded navigation.
- **Dashboard, Sidebar, Profile & Settings**: Personalized greeting, real library metrics, collapsible sidebar routing, and functional profile/notification updates.

### Completed — Day 2: Smart PDF Processing, Document Intelligence & RAG Infrastructure
- **PDF Validation & Extraction (`services/pdf_processor.py`)**:
  - Validates genuine `%PDF-` file signatures, file sizes (configurable `MAX_UPLOAD_SIZE_MB`, default `25 MB`), corrupted files, empty PDFs, password-protected PDFs, and image-only/scanned PDFs (reporting clearly that OCR is not yet available).
  - Uses **PyMuPDF (`fitz`)** to extract cleaned text **page by page**, preserving exact 1-indexed page numbers, paragraph boundaries, and mathematical expressions.
  - Prevents duplicate per-user uploads via SHA-256 content hashing.
- **Intelligent Page-Aware Chunking (`services/text_splitter.py`)**:
  - Uses **LangChain `RecursiveCharacterTextSplitter`** (default `CHUNK_SIZE=1000`, `CHUNK_OVERLAP=150`) per page so every chunk retains `document_id`, `user_id`, `document_name`, `page_number`, `chunk_index`, and `source` metadata.
- **Local Semantic Embeddings (`services/embedding_service.py`)**:
  - Generates normalized 384-dimensional embeddings locally using **Hugging Face Sentence Transformers** (`sentence-transformers/all-MiniLM-L6-v2`) with `@st.cache_resource` + in-process caching and batch encoding. No external embedding API calls are required.
- **Persistent ChromaDB Vector Storage & User Isolation (`services/vector_store.py`)**:
  - Stores chunks, embeddings, and metadata persistently in `data/vector_store/` (`hnsw:space="cosine"`).
  - Enforces strict `user_id` metadata filtering and SQLite ownership checks across retrieval and deletion operations so students can never view, query, or delete another user's private materials.
- **Upgraded My Library & Document Details (`pages/library.py`, `services/document_service.py`)**:
  - Drag-and-drop PDF upload with multi-stage progress (`Reading PDF...` → `Extracting text...` → `Creating text chunks...` → `Generating embeddings...` → `Saving document knowledge...` → `Processing complete.`).
  - Real-time KPI cards (total documents, processed ready, pages indexed, knowledge chunks), search, status filter, sort controls, document details view with **page-numbered text previews**, and atomic deletion across ChromaDB, filesystem (`data/uploads/`), and SQLite.
- **RAG Retrieval Foundation (`services/retrieval_service.py`)**:
  - Exposes `retrieve_relevant_chunks(query, user_id, document_ids=None, top_k=5)` returning ranked `RetrievedChunk` matches with text, document name, page number, distance, and similarity score ready for Day 3 Gemini RAG synthesis.

### Upcoming Milestones (Days 3–5)
- **Day 3 — Ask Mentora**: Gemini-powered conversational RAG assistant using `retrieve_relevant_chunks` with page-level source citations.
- **Day 4 — Smart Summaries & MCQ Practice**: Automated chapter summaries and interactive active-recall quizzes grounded in indexed PDFs.
- **Day 5 — Exam Preparation & Quick Revision**: High-yield exam question sets, model answers, and concise revision sheets.

---

## PDF & RAG Pipeline Architecture

```mermaid
flowchart LR
    Upload["Student PDF Upload"] --> Validate["PDF Signature, Size & Hash Check"]
    Validate --> Extract["PyMuPDF Page-by-Page Extraction"]
    Extract --> Split["LangChain Recursive Splitter (~1000 chars / 150 overlap)"]
    Split --> Embed["SentenceTransformers all-MiniLM-L6-v2 (384-d)"]
    Embed --> Chroma["Persistent ChromaDB (data/vector_store/)"]
    Validate --> SQLite["SQLite Document Metadata (data/mentora.db)"]
    Query["Day 3+ Natural-Language Query"] --> EmbedQ["Query Embedding"]
    EmbedQ --> Retrieve["retrieve_relevant_chunks(query, user_id)"]
    Chroma --> Retrieve
    SQLite --> Retrieve
```

---

## Technology Stack

- **Frontend & App Framework:** Python 3.10+, Streamlit, Custom CSS3 / HTML5 / SVG
- **PDF & Text Processing:** PyMuPDF (`pymupdf`), LangChain Text Splitters (`langchain-text-splitters`)
- **Embeddings & Vector Database:** `sentence-transformers` (`all-MiniLM-L6-v2`), `chromadb` (persistent local storage)
- **Database & Auth Security:** SQLite, SQLAlchemy 2.0, `bcrypt`, Streamlit session-state guards
- **Configuration & Testing:** `python-dotenv`, `pydantic`, `pytest`

---

## Project Folder Structure

```text
Mentora/
│
├── .streamlit/
│   └── config.toml
├── app.py
├── requirements.txt
├── .env.example
├── .gitignore
├── README.md
│
├── assets/
│   ├── styles.css
│   ├── animations.css
│   ├── logo.svg
│   └── images/
│
├── auth/
│   ├── __init__.py
│   ├── authentication.py
│   ├── database.py
│   ├── models.py
│   └── security.py
│
├── core/
│   ├── __init__.py
│   ├── config.py
│   └── session.py
│
├── services/
│   ├── __init__.py
│   ├── pdf_processor.py       # PDF validation, SHA-256, PyMuPDF extraction
│   ├── text_splitter.py       # Page-preserving LangChain chunking
│   ├── embedding_service.py   # Cached SentenceTransformer batch embeddings
│   ├── vector_store.py        # Persistent ChromaDB + user-isolated queries
│   ├── document_service.py    # Ingestion, library queries, previews, deletion
│   └── retrieval_service.py   # Semantic RAG chunk retrieval API
│
├── pages/
│   ├── __init__.py
│   ├── auth_pages.py
│   ├── components.py
│   ├── welcome.py
│   ├── dashboard.py
│   ├── library.py             # Functional PDF upload, library, details & delete
│   ├── chat.py                # Day 3 preview
│   ├── summaries.py           # Day 4 preview
│   ├── mcq_practice.py        # Day 4 preview
│   ├── exam_preparation.py    # Day 5 preview
│   ├── revision.py            # Day 5 preview
│   ├── settings.py
│   └── profile.py
│
├── utils/
│   ├── __init__.py
│   ├── helpers.py
│   ├── logger.py
│   └── validators.py
│
├── data/
│   └── .gitkeep               # Runtime SQLite DB, uploads/, and vector_store/ (gitignored)
│
└── tests/
    ├── __init__.py
    ├── test_app_flows.py
    ├── test_authentication.py
    ├── test_database.py
    ├── test_pdf_processor.py
    ├── test_text_splitter.py
    ├── test_embeddings.py
    ├── test_vector_store.py
    ├── test_document_service.py
    └── test_retrieval.py
```

---

## Installation & Configuration

### 1. Clone and Set Up a Virtual Environment
```bash
git clone https://github.com/VamsiKamaL07/Mentora.git
cd Mentora
python -m venv .venv
```
Activate on Windows (PowerShell):
```powershell
.\.venv\Scripts\Activate.ps1
```
Activate on macOS / Linux:
```bash
source .venv/bin/activate
```

### 2. Install Dependencies
```bash
pip install -r requirements.txt
```

### 3. Configure Environment Variables
```powershell
Copy-Item .env.example .env
```
Key Day 2 variables in `.env`:
- `UPLOAD_DIR=data/uploads`
- `VECTOR_STORE_DIR=data/vector_store`
- `CHROMA_COLLECTION_NAME=mentora_documents`
- `EMBEDDING_MODEL=sentence-transformers/all-MiniLM-L6-v2`
- `CHUNK_SIZE=1000`
- `CHUNK_OVERLAP=150`
- `MAX_UPLOAD_SIZE_MB=25`

---

## Running the Application & Tests

```bash
# Start Mentora
streamlit run app.py

# Run all unit, integration, and Streamlit UI tests
pytest -v
```

---

## GitHub Repository

- **Repository:** [https://github.com/VamsiKamaL07/Mentora](https://github.com/VamsiKamaL07/Mentora)
- **Owner:** VamsiKamaL07 (`vamsikamalc@gmail.com`)
