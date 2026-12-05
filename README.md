# MailMind AI

A free, locally running **Agentic AI Smart Email Assistant** powered by **Ollama (`qwen2.5:3b`)**, **LangChain**, **LangGraph**, **FastAPI**, **SQLite**, and **React + Vite**.

> **Full Engineering & Learning Journal:** See [DEVELOPMENT_GUIDE.md](./DEVELOPMENT_GUIDE.md) for architecture details, module-by-module design decisions, reusable Agentic AI concepts, and test reports.

## Project Structure

- `backend/` – Python FastAPI server, centralized Ollama LLM configuration, and future LangGraph agents, IMAP/SMTP services, Pydantic schemas, and SQLite/SQLAlchemy models.
- `frontend/` – React + Vite AI dashboard for backend status monitoring and future email intelligence & human-in-the-loop approval.
- `docs/` – Additional architecture diagrams and reference notes.
- `DEVELOPMENT_GUIDE.md` – Comprehensive engineering and learning guide.

## Quick Start (Phase 1)

### 1. Ensure Ollama is running with `qwen2.5:3b`
```powershell
ollama list
```

### 2. Backend Setup & Run
```powershell
cd backend
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

### 3. Frontend Setup & Run
```powershell
cd frontend
npm install
npm run dev
```

### 4. Run Backend Tests
```powershell
cd backend
.\.venv\Scripts\Activate.ps1
pytest
```

---

## Phase 2 — Email Connectivity & Authentication

Phase 2 adds a secure local email connectivity layer (IMAP/SMTP) on top of the Phase 1 foundation. No email intelligence, classification, or AI workflows are implemented in this phase.

### 1. Backend email API
From `backend/` with the virtual environment activated:
```powershell
.\.venv\Scripts\Activate.ps1
uvicorn app.main:app --reload --port 8000
```
Email endpoints (CORS-enabled for the Vite frontend on `:5173`):
- `GET    /api/email/providers`   — supported providers (non-sensitive)
- `POST   /api/email/configure`   — configure an email account
- `POST   /api/email/test/imap`   — test IMAP connectivity & authentication
- `POST   /api/email/test/smtp`   — test SMTP connectivity & authentication (NOOP only)
- `GET    /api/email/status`      — connection status (no credentials)
- `GET    /api/email/folders`     — list IMAP mailbox folders
- `GET    /api/email/inbox`       — recent inbox message metadata
- `GET    /api/email/inbox/{uid}` — metadata for one message
- `DELETE /api/email/disconnect`  — disconnect and clear credentials from memory

Swagger docs: `http://127.0.0.1:8000/docs`

### 2. Frontend email connection interface
From `frontend/`:
```powershell
npm install
npm run dev -- --port 5173
```
Open `http://localhost:5173/` and use the **Connect an email account** card to select a provider, enter credentials, and test IMAP/SMTP connectivity.

### 3. Run all backend tests
```powershell
cd backend
.\.venv\Scripts\Activate.ps1
pytest
```

### Security notes
- Credentials are accepted via the API and held in backend memory only; they are never returned in responses, never logged, and never written to disk (Phase 2 limitation).
- TLS is enforced with certificate validation. No email is ever sent during connectivity tests (SMTP `NOOP` only).
- See `DEVELOPMENT_GUIDE.md` and `docs/PHASE_2_EMAIL_CONNECTIVITY.md` for full details.

