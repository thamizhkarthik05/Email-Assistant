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
