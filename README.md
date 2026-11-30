# PlacementPrep AI — PSG College of Technology

An internal AI-powered placement preparation platform for eligible students of PSG College of Technology (`PC`, `PW`, `PD`, `PT`), built using historical placement records (2019–2022 batches).

## Architecture (Phase 1 Baseline)

- **Frontend:** React + Vite + Tailwind CSS (`frontend/`)
- **Backend:** Python + FastAPI + Pydantic Settings (`backend/`)
- **Testing:** Pytest (`backend/tests/`)

## Local Setup (Phase 1)

### 1. Backend

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env
uvicorn app.main:app --reload --port 8000
```

Run backend tests:

```powershell
cd backend
.\.venv\Scripts\pytest.exe -v
```

### 2. Frontend

```powershell
cd frontend
npm install
copy .env.example .env
npm run dev
```

Open `http://localhost:5173` in your browser to verify live connectivity to `http://localhost:8000/api/health`.

