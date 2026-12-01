# PlacementPrep AI — AMCS

An AI-powered placement intelligence and mock interview platform built for AMCS department students (`PC`, `PW`, `PD`, `PT`), grounded in anonymized historical placement experiences (2019–2023 batches).

## Core Features

- **Institutional Google OIDC Authentication:** Backend-verified Google ID tokens restricted to `@psgtech.ac.in` roll-number patterns (`\d{2}(pc|pw|pd|pt)\d+@psgtech\.ac\.in`) with stateless HS256 JWT sessions and rate limiting.
- **PII-Safe Data Ingestion:** Extracts text from `.pdf` (`PyMuPDF`) and `.docx` (`python-docx`, paragraphs + tables) records across 2019–2023 batches, scrubs student names/emails/phones/roll numbers/URLs, and produces anonymized chunks.
- **Hybrid RAG Placement Chatbot:** Local `all-MiniLM-L6-v2` embeddings in `ChromaDB` combined with `BM25` keyword search via Reciprocal Rank Fusion (RRF), dynamic `top_k` with cross-company aggregation diversity, prompt-injection defense, and `Gemini` SSE streaming with year/company/round citations.
- **AI Mock Interview Simulator & Voice I/O:** PostgreSQL/Supabase `question_bank` (`802` deduplicated questions across 32+ companies), non-repeating company/domain/mixed sessions, Browser Web Speech API TTS/STT (with editable transcripts & typed fallback), 10-mark Pydantic-validated rubric evaluations (`4 + 2 + 2 + 2`), adaptive follow-ups, and final reports.
- **Performance Dashboard:** Per-student interview history, overall & rubric averages, domain-wise score breakdown, weak-topic detection, and personalized preparation recommendations.

## Tech Stack

- **Frontend:** React + Vite + Tailwind CSS + Browser Web Speech API (`frontend/`)
- **Backend:** Python + FastAPI + SQLAlchemy + Pydantic (`backend/`)
- **Databases:** Supabase PostgreSQL (`question_bank`, `interview_sessions`, `interview_turns`) + ChromaDB (`all-MiniLM-L6-v2`)
- **LLM & Retrieval:** Gemini API (`gemini-3-flash-preview`), `sentence-transformers`, `rank-bm25`, Reciprocal Rank Fusion
- **Testing:** Pytest (`backend/tests/`)

## Local Setup

### 1. Backend

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env
# Fill GOOGLE_CLIENT_ID, JWT_SECRET_KEY, SUPABASE_DB_URL, and GEMINI_API_KEY in backend/.env
```

Optional offline pipeline (if indexing your own local records in `backend/data/raw/`):

```powershell
.\.venv\Scripts\python.exe -m scripts.ingest_docs
.\.venv\Scripts\python.exe -m scripts.build_index
.\.venv\Scripts\python.exe -m scripts.extract_questions --mode llm
```

Run backend server & tests:

```powershell
.\.venv\Scripts\uvicorn.exe app.main:app --reload --port 8000
.\.venv\Scripts\pytest.exe -v
```

### 2. Frontend

```powershell
cd frontend
npm install
copy .env.example .env
# Fill VITE_GOOGLE_CLIENT_ID in frontend/.env
npm run dev
```

Open `http://localhost:5173` in Google Chrome or Microsoft Edge.
