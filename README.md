# Mentora

**Learn smarter. Remember longer.**

Mentora is an AI-powered personal study assistant built to help students turn academic PDFs into an interactive, memorable learning workspace. Over a structured 5-day build, Mentora evolves from a polished authentication and workspace foundation into a full Retrieval-Augmented Generation (RAG) study companion capable of document chat, summaries, active-recall MCQs, exam preparation, and concise revision notes.

---

## Problem Statement

Students frequently juggle hundreds of pages of lecture slides, textbooks, and research PDFs across courses. Passive re-reading makes it difficult to locate exact explanations quickly, check comprehension before exams, or synthesize concise revision materials.

## Objectives

- Provide a calm, distraction-free study workspace tailored for long reading and learning sessions.
- Establish secure, modular local authentication and user profile persistence for MVP development.
- Architect a clean separation between UI views, session state, database persistence, and upcoming AI/RAG services.
- Prepare extensible routes and data models for PDF ingestion, vector indexing, conversational Q&A, summaries, MCQs, and exam prep in Days 2–5.

---

## Features Implemented on Day 1

- **Cinematic 3D Book-Opening Welcome Screen**
  - Pure CSS 3D hardcover book animation with gently flipping pages, warm golden ambient lighting, floating illuminated dust particles, subtle camera zoom, and progressive brand reveal.
  - Plays once per browser session, respects `prefers-reduced-motion`, and includes an immediate **Skip intro** button alongside **Start Learning** so the app is never blocked.
- **Warm Ivory & Mocha Design System**
  - Custom stylesheet (`assets/styles.css`), custom SVG brand crest (`assets/logo.svg`), and aligned `.streamlit/config.toml` light theme palette (`#FAF7F0`, `#F0E8DA`, `#8B654A`, `#38291F`, `#71533D`, `#B68B65`).
- **Working Authentication & Session Management**
  - Login and Signup flows with live show/hide password toggles, Remember Me email pre-fill, Forgot Password guidance, Terms acceptance, input validation, and duplicate email prevention.
  - Passwords hashed with salted `bcrypt` and stored in local SQLite via SQLAlchemy 2.0.
  - Modular `LocalSQLiteAuthService` and `AuthProvider` protocol so cloud auth providers can be swapped in later without rewriting UI pages.
  - Session-state route protection across every workspace page and clean logout.
- **Main Dashboard & Collapsible Sidebar Navigation**
  - Personalized time-of-day greeting, current date, live PDF count from SQLite, quick actions, 6 learning suite cards, honest empty-state guidance, and a getting-started checklist.
  - Collapsible sidebar routing to **Home**, **My Library**, **Ask Mentora**, **Summaries**, **MCQ Practice**, **Exam Preparation**, **Revision Notes**, **Settings**, **Profile**, and **Logout**.
- **Functional Profile & Settings**
  - View account details, edit and persist display name, toggle notification preferences, preview the active theme palette, and log out.

> **Note:** AI-powered PDF upload, RAG Q&A, summaries, MCQs, exam preparation, and revision note generation are scheduled for Days 2–5 and currently display structured preview states rather than simulated AI outputs.

---

## Technology Stack

### Day 1 Active Stack
- **Frontend & App Framework:** Python 3.10+, Streamlit, Custom CSS3 / HTML5 / SVG
- **Database & ORM:** SQLite, SQLAlchemy 2.0
- **Security:** `bcrypt` salted password hashing, Streamlit session-state guards
- **Configuration & Testing:** `python-dotenv`, `pytest`

### Planned AI & RAG Stack (Days 2–5)
- **LLM & Orchestration:** Google Gemini API, LangChain, Pydantic
- **Embeddings & Vector Store:** Hugging Face Sentence Transformers, ChromaDB
- **PDF Processing:** PyMuPDF

---

## Project Architecture & Folder Structure

Mentora follows a modular layered architecture separating configuration (`core/`), authentication and storage (`auth/`), validation/formatting (`utils/`), styling (`assets/`), and routed UI modules (`pages/`).

```text
Mentora/
│
├── .streamlit/
│   └── config.toml            # Streamlit light theme & client navigation settings
├── app.py                     # Main entrypoint, session bootstrapping, sidebar & router
├── requirements.txt           # Day 1 dependencies (+ planned Days 2-5 stack comments)
├── README.md
├── .env.example               # Template environment configuration (no secrets committed)
├── .gitignore
│
├── assets/
│   ├── styles.css             # Warm ivory & mocha design system
│   ├── animations.css         # 3D book-opening splash keyframes & reduced-motion rules
│   ├── logo.svg               # Custom Mentora emblem
│   └── images/
│
├── auth/
│   ├── __init__.py
│   ├── authentication.py      # Modular AuthService & AuthProvider protocol
│   ├── database.py            # SQLAlchemy engine & transactional session manager
│   ├── models.py              # User & Document ORM models
│   └── security.py            # Salted bcrypt hashing & verification
│
├── core/
│   ├── __init__.py
│   ├── config.py              # python-dotenv settings & logging setup
│   └── session.py             # Centralized session_state keys & auth guards
│
├── pages/
│   ├── __init__.py
│   ├── auth_pages.py          # Login & Signup views
│   ├── components.py          # Shared UI helpers & coming-soon page template
│   ├── welcome.py             # Cinematic 3D book splash view
│   ├── dashboard.py           # Main student dashboard
│   ├── library.py             # Day 2 preview: Smart PDF Library
│   ├── chat.py                # Day 3 preview: Ask Mentora
│   ├── summaries.py           # Day 4 preview: Smart Summaries
│   ├── mcq_practice.py        # Day 4 preview: Practice MCQs
│   ├── exam_preparation.py    # Day 5 preview: Exam Preparation
│   ├── revision.py            # Day 5 preview: Quick Revision Notes
│   ├── settings.py            # Functional workspace & notification settings
│   └── profile.py             # Functional student profile editor
│
├── utils/
│   ├── __init__.py
│   ├── helpers.py             # Greetings, HTML escaping, SVG & CSS asset loaders
│   └── validators.py          # Name, email, and password validation rules
│
├── data/
│   └── .gitkeep               # Local SQLite database created here at runtime (gitignored)
│
└── tests/
    ├── __init__.py
    ├── test_authentication.py # Auth service, hashing, validation, & profile tests
    └── test_database.py       # SQLite schema, uniqueness, & cascade tests
```

---

## Installation & Setup

### 1. Clone the Repository
```bash
git clone https://github.com/VamsiKamaL07/Mentora.git
cd Mentora
```

### 2. Create and Activate a Virtual Environment (Recommended)
On Windows (PowerShell):
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

On macOS / Linux:
```bash
python3 -m venv .venv
source .venv/bin/activate
```

### 3. Install Dependencies
```bash
pip install -r requirements.txt
```

### 4. Configure Environment Variables
Copy `.env.example` to `.env` and update any values as needed:
```powershell
Copy-Item .env.example .env
```
Do **not** commit `.env` or database files (`data/*.db`) to version control. Both are excluded in `.gitignore`.

---

## How to Run the Application

```bash
streamlit run app.py
```
Then open the local URL printed by Streamlit (typically `http://localhost:8501`) in your browser.

### Run Automated Tests
```bash
pytest -v
```

---

## Authentication Architecture (Day 1 MVP)

- **Local Persistence:** User accounts and profile preferences are stored in a local SQLite database (`data/mentora.db` by default).
- **Password Security:** Plaintext passwords are never stored. Every password is validated and hashed using salted `bcrypt` (`auth/security.py`) before persistence.
- **Session Protection:** Authenticated routes require both `is_authenticated` and a valid `user_id` inside `st.session_state`. Streamlit's automatic `pages/` sidebar menu is disabled in `.streamlit/config.toml` (`showSidebarNavigation = false`) so unauthenticated visitors cannot bypass the login gate.
- **Scope Note:** This SQLite + Streamlit session implementation is intended as a local MVP foundation and is designed around a clean `AuthProvider` contract so a production identity provider can be integrated later.

---

## Upcoming Development Milestones

- **Day 2:** PDF upload, PyMuPDF text extraction, chunking pipeline, and ChromaDB vector indexing inside **My Library**.
- **Day 3:** RAG-powered conversational Q&A with page citations in **Ask Mentora**.
- **Day 4:** Structured **Smart Summaries** and interactive **MCQ Practice** generation.
- **Day 5:** **Exam Preparation** question sets, **Quick Revision Notes**, and final polish.

---

## GitHub Repository

- **Repository:** [https://github.com/VamsiKamaL07/Mentora](https://github.com/VamsiKamaL07/Mentora)
- **Owner:** VamsiKamaL07 (`vamsikamalc@gmail.com`)
