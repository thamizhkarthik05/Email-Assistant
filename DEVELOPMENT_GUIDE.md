# MailMind AI – Development Guide

> **Living Engineering & Learning Journal**
> This document teaches **how and why** MailMind AI is architected, built, tested, and debugged across every phase and module.

---

## 1. Project Overview

### Problem Statement
Knowledge workers, students, and developers receive high volumes of emails daily—ranging from urgent deadline-driven requests and academic/work notifications to newsletters and low-priority updates. Manually triaging inboxes, extracting deadlines, and drafting context-appropriate replies is time-consuming, error-prone, and mentally taxing. Meanwhile, sending private email content to third-party cloud LLM APIs raises privacy, cost, and vendor-lock-in concerns.

### Objectives
Build **MailMind AI**, a completely free, locally running **Agentic AI Smart Email Assistant** that:
1. Connects to an existing email account using standard **IMAP**.
2. Retrieves and parses incoming emails safely.
3. Classifies emails into categories (e.g., urgent, action required, informational, spam/low priority).
4. Identifies priority and urgency.
5. Extracts important dates, deadlines, and action items.
6. Decides what action is required using an agentic workflow.
7. Generates contextual email replies via a local LLM.
8. Reviews and validates generated replies before proposing them.
9. Enforces **Human-in-the-Loop (HITL)** approval before any email action.
10. Saves approved replies as email drafts via IMAP/SMTP.
11. Displays email intelligence, drafts, and execution history in a **React** dashboard.

### Project Features (Target Roadmap)
- 100% local, zero-cost LLM inference using **Ollama (`qwen2.5:3b`)**.
- Modular **FastAPI** backend with structured validation (**Pydantic**).
- **LangGraph** multi-step agentic orchestration with **LangChain** LLM abstractions.
- Persistent **SQLite + SQLAlchemy** storage for emails, analysis, and execution history.
- **React + Vite** AI SaaS dashboard for human review and approval.

### Technology Stack

| Layer | Technology | Purpose |
|---|---|---|
| Programming Language | Python 3.11 | Core backend, parsing, agent orchestration |
| Agent Orchestration | LangGraph | Stateful, multi-step agent workflows & conditional routing |
| LLM Framework | LangChain (`langchain-ollama`) | Standardized LLM interface, prompts, structured output |
| Local LLM | Ollama – `qwen2.5:3b` | Free, private, local language model inference |
| Backend Framework | FastAPI + Uvicorn | High-performance REST API with automatic OpenAPI docs |
| Frontend | React + Vite | Fast, modular, responsive web dashboard |
| Database & ORM | SQLite + SQLAlchemy | Lightweight local persistence & relational modeling |
| Email Protocols | IMAP / SMTP (`imap-tools`, `email`) | Standard email retrieval, parsing, and draft creation |
| Testing | Pytest + HTTPX | Unit, mock, integration, and API testing |
| Version Control | Git | Source tracking and safe configuration management |

### Overall Architecture (Target)

```text
+-----------------------------------------------------------------------+
|                        React + Vite Frontend                          |
|   (Dashboard, Connection Status, Email Intelligence, HITL Approval)   |
+-----------------------------------+-----------------------------------+
                                    | HTTP / JSON (REST API + CORS)
                                    v
+-----------------------------------------------------------------------+
|                           FastAPI Backend                             |
|   API Routes (/ , /health , ...)  -->  Services  -->  LangGraph Agents |
+-------------------+-------------------------------+-------------------+
                    |                               |
                    v                               v
        +-----------------------+       +-----------------------+
        |   SQLite / SQLAlchemy |       |  Ollama (qwen2.5:3b)  |
        |   (State & History)   |       |  http://localhost:11434|
        +-----------------------+       +-----------------------+
                    ^
                    | (Future Phases: IMAP / SMTP)
        +-----------------------+
        |   Email Server (IMAP) |
        +-----------------------+
```

### Development Roadmap
- **Phase 1 (Current)**: Project Initialization, Environment Setup & Foundational Architecture.
- **Phase 2+ (Future, Not Yet Authorized)**: Email Connectivity (IMAP), Parsing, Database Persistence, Agentic Classification & Extraction, Reply Generation & Review, Human-in-the-Loop Approval, Draft Saving, Dashboard Integration, and End-to-End QA.

---

## 2. Development Environment

Recorded during **Module 1.1** inspection on Windows:

| Component | Detected Version / Value | Status |
|---|---|---|
| Operating System | Microsoft Windows 11 Home Single Language | PASS |
| CPU | AMD Ryzen 5 5600H (12 logical processors) | PASS |
| RAM | 13.86 GB total / 1.54 GB free at inspection time | WARNING |
| Disk Space (`C:`) | 69.6 GB free | PASS |
| Python | `3.11.4` | PASS |
| pip | `24.3.1` | PASS |
| Node.js | `v25.8.2` | PASS |
| npm | `11.11.1` | PASS |
| Git | `2.43.0.windows.1` | PASS |
| VS Code | `1.149.0` | PASS |
| Ollama CLI | `0.40.21` | PASS |
| Local Model | `qwen2.5:3b` (`357c53fb659c`, 1.9 GB) | PASS |
| Ollama HTTP Server | `http://localhost:11434/api/tags` reachable | PASS |
| Existing MailMind Files | `0` files in workspace (clean directory) | PASS |

---

## 3. Phase 1 – Development Journal

### Module 1.1 – Existing Environment Inspection

#### Module Objective
Verify all required local tools, runtimes, Ollama server connectivity, `qwen2.5:3b` availability, system resources, and existing workspace files before writing any code or installing packages. This prevents duplicate installations, version surprises, and accidental overwriting of existing work.

#### Technologies Used
- Windows PowerShell 5.1
- Python CLI, pip, Node.js, npm, Git, VS Code CLI (`code`), Ollama CLI & REST API (`http://localhost:11434/api/tags`)

#### Architecture
Pre-flight verification layer before creating the project structure, virtual environment, or code.

#### Implementation Process
1. Checked workspace directory contents (`Get-ChildItem -Force`).
2. Queried versions of Python, pip, Node.js, npm, Git, VS Code, and Ollama.
3. Verified `qwen2.5:3b` via `ollama list` and confirmed the Ollama daemon HTTP API responded on port `11434`.
4. Inspected CPU, RAM, and disk space using `Get-CimInstance` and `Get-PSDrive`.

#### Important Code
PowerShell inspection commands (no application source files created in Module 1.1).

#### Technical Concepts
- **Local Daemon Verification**: Checking both `ollama list` (CLI) and `http://localhost:11434/api/tags` (HTTP API) confirms not only that the model weights exist on disk, but that the background inference server is actively listening.
- **Resource Awareness for Local LLMs**: Unlike cloud APIs, local inference consumes local RAM/VRAM. A 3B quantized model (~1.9 GB on disk) needs ~2–3 GB of available memory when loaded.

#### Engineering Decisions
- **Reuse existing Ollama + `qwen2.5:3b`**: Both are already installed and reachable; no duplicate downloads needed.
- **Use a project-local `.venv`**: Global Python already has many unrelated packages (`Django`, `tensorflow`, `streamlit`, etc.). Isolating MailMind AI in `backend/.venv` avoids dependency conflicts.

#### Commands Executed
```powershell
python --version; pip --version; node --version; npm --version; git --version; code --version; ollama --version
ollama list
Invoke-RestMethod -Uri "http://localhost:11434/api/tags" -TimeoutSec 5
```

#### Errors Encountered
- None during Module 1.1 checks. (Note: earlier `git status` walked up to a parent repository in `C:\Users\kaart` because no `.git` exists in the project folder yet—this will be addressed cleanly in Module 1.7.)

#### Debugging Process
Not applicable (all checks succeeded).

#### Solutions
- **Low Free RAM Warning (1.54 GB free of 13.86 GB)**: Documented as a resource warning. Closing heavy background apps when running `qwen2.5:3b` inference will prevent excessive paging/slowdowns.

#### Testing
All 12 environment checks were executed live:
- Python (`3.11.4`): **PASS**
- pip (`24.3.1`): **PASS**
- Node.js (`v25.8.2`): **PASS**
- npm (`11.11.1`): **PASS**
- Git (`2.43.0.windows.1`): **PASS**
- VS Code (`1.149.0`): **PASS**
- Ollama (`0.40.21`): **PASS**
- `ollama list` (`qwen2.5:3b`): **PASS**
- Ollama HTTP API (`http://localhost:11434/api/tags`): **PASS**
- System Resources (CPU/Disk PASS; Free RAM 1.54 GB): **WARNING**
- Existing MailMind AI files (`0` files): **PASS**

#### Reusable Agentic AI Concepts
- **REUSABLE AGENTIC AI CONCEPT – Pre-Flight Environment & Model Readiness Check**: Every local Agentic AI project (coding assistants, RAG systems, cybersecurity agents) should verify local runtime, model weights, daemon port availability, and memory headroom before initialization.

#### Learning Outcomes
- How to audit a Windows development environment systematically.
- How to verify local Ollama model availability both via CLI and HTTP API.
- Why memory headroom matters for local LLM inference.

---

### Module 1.2 – Project Architecture and Directory Structure

#### Module Objective
Establish a clean, modular, scalable directory layout separating backend AI/API logic, frontend UI, tests, and documentation before writing application code.

#### Technologies Used
- File system organization, Python package conventions (`__init__.py`), Markdown documentation (`README.md`, `DEVELOPMENT_GUIDE.md`).

#### Architecture
```text
EMAIL ASSISSTANT/
├── backend/
│   ├── app/
│   │   ├── agents/       # Future: LangGraph nodes, state graphs, conditional routing
│   │   ├── services/     # Future: IMAP/SMTP clients, email parser, business logic
│   │   ├── schemas/      # Future: Pydantic request/response & structured LLM output schemas
│   │   ├── database/     # Future: SQLAlchemy models, SQLite session & repositories
│   │   ├── api/          # Future: Modular FastAPI routers
│   │   ├── __init__.py   # Marks app as an importable Python package
│   │   ├── config.py     # (Module 1.4) Centralized Pydantic settings
│   │   ├── llm.py        # (Module 1.4) Reusable ChatOllama abstraction
│   │   └── main.py       # (Module 1.5) FastAPI application entry point
│   └── tests/            # Pytest unit, mock, and integration tests
├── frontend/
│   └── src/
│       ├── components/   # Reusable UI components (cards, status badges)
│       ├── pages/        # Top-level route/dashboard views
│       ├── services/     # Reusable HTTP API client layer
│       ├── hooks/        # Custom React state/data-fetching hooks
│       └── assets/       # Static styles, icons, images
├── docs/                 # Supplemental architecture notes
├── DEVELOPMENT_GUIDE.md  # Comprehensive engineering & learning journal
└── README.md             # Concise project overview & quickstart
```

#### Implementation Process
1. Created all backend, frontend, test, and documentation directories without adding unnecessary placeholder files.
2. Added `backend/app/__init__.py` so `app.*` imports resolve cleanly from `backend/`.
3. Created `README.md` with project overview, structure, and quickstart commands linking to `DEVELOPMENT_GUIDE.md`.

#### Important Code
- `backend/app/__init__.py`
- `README.md`

#### Technical Concepts
- **Why Backend and Frontend Are Separated**:
  - **Independent lifecycles & toolchains**: Python/FastAPI runs on Uvicorn (`:8000`) while React/Vite runs on Node (`:5173`), allowing independent scaling, testing, and deployment.
  - **Security & Secret Isolation**: IMAP credentials, LLM endpoints, and SQLite files stay on the backend; the browser never sees secrets.
  - **API-First Contract**: Any client (web UI, CLI, mobile app) can consume the same FastAPI REST endpoints.
- **Modular Architecture**: Grouping by responsibility (`agents/`, `services/`, `schemas/`, `database/`, `api/`) prevents "spaghetti monoliths" where HTTP handlers, SQL queries, and LLM prompts are tangled in one file.

#### Engineering Decisions
- **Avoided empty placeholder `.py` files**: Future modules (`agents`, `services`, `schemas`, `database`, `api`) have directories ready, but no premature code or dummy files were added, preserving strict Phase 1 boundaries.

#### Commands Executed
```powershell
New-Item -ItemType Directory -Path ... -Force
Get-ChildItem -Recurse -Directory | Select-Object FullName
```

#### Errors Encountered
None.

#### Debugging Process
Not applicable.

#### Solutions
Not applicable.

#### Testing
- Verified all 16 expected directories exist via `Get-ChildItem -Recurse -Directory`: **PASS**.
- Verified `README.md` and `backend/app/__init__.py` exist: **PASS**.

#### Reusable Agentic AI Concepts
- **REUSABLE AGENTIC AI CONCEPT – Layered Agentic Architecture (`api` / `services` / `agents` / `schemas` / `database`)**: This exact folder layout transfers directly to **AI Research Assistants** (web-search services + synthesis agents), **AI Coding Agents** (repo-tool services + planner/coder/reviewer graphs), and **Cybersecurity Investigation Agents** (log-parser services + triage/remediation graphs).

#### Learning Outcomes
- Why separating frontend, API, services, schemas, database, and agents keeps Agentic AI systems maintainable and testable.

---

### Module 1.3 – Python Backend Environment

#### Module Objective
Create an isolated, reproducible Python virtual environment (`backend/.venv`), define bounded dependencies in `backend/requirements.txt`, install all Phase 1 packages, and verify zero conflicts and clean imports.

#### Technologies Used
- Python `venv` module
- `pip` (`26.3`)
- `pytest` (`9.2.0`)
- Core libraries: `langchain` (`1.5.2`), `langchain-core` (`1.9.1`), `langchain-ollama` (`1.2.0`), `langgraph` (`1.2.25`), `fastapi` (`0.165.2`), `uvicorn` (`0.55.0`), `pydantic` (`2.14.4`), `pydantic-settings` (`2.16.4`), `sqlalchemy` (`2.1.10`), `imap-tools` (`1.16.0`), `python-dotenv` (`1.2.4`), `httpx` (`0.29.0`).

#### Architecture
`backend/.venv` provides an isolated Python runtime dedicated to MailMind AI's backend, independent of the global Windows Python site-packages.

#### Implementation Process
1. Authored `backend/requirements.txt` with compatible major-version bounds (e.g., `>=1.3.0,<2.0.0`).
2. Created `backend/.venv` using `python -m venv backend\.venv`.
3. Upgraded `pip` inside the venv and installed `backend/requirements.txt`.
4. Created `backend/tests/test_dependencies.py` to assert `.venv` isolation and verify all 13 required packages import cleanly.
5. Ran `pip check` and `pytest -v tests/test_dependencies.py`.

#### Important Code
- `backend/requirements.txt`
- `backend/tests/test_dependencies.py`

#### Technical Concepts
- **What is a Virtual Environment?** A self-contained directory (`backend/.venv`) containing its own Python interpreter symlink/copy and `Lib/site-packages` folder.
- **Why Dependency Isolation Is Necessary**: The global Python environment on this machine already contains unrelated frameworks (`Django`, `tensorflow`, `streamlit`). Without isolation, upgrading a shared library (like `pydantic` or `httpx`) for one project can silently break another.
- **What is `requirements.txt`?** A declarative manifest listing a project's Python dependencies and version constraints so any developer (or CI runner) can recreate the exact environment via `pip install -r requirements.txt`.
- **Why Version-Control Dependencies**: Committing `requirements.txt` (while excluding `.venv/` in `.gitignore`) ensures reproducibility across machines without bloating Git with thousands of binary files.

#### Engineering Decisions
- **Bounded version ranges (`>=X,<Y`)**: Allows safe patch/minor updates while protecting against breaking major-version changes.
- **Dedicated `test_dependencies.py`**: Automated verification catches missing or broken imports immediately instead of failing at runtime.

#### Commands Executed
```powershell
python -m venv backend\.venv
.\backend\.venv\Scripts\Activate.ps1
pip install --upgrade pip
pip install -r backend\requirements.txt
pip check
pytest -v tests/test_dependencies.py
```

#### Errors Encountered
None.

#### Debugging Process
Not applicable.

#### Solutions
Not applicable.

#### Testing
- `pip check`: **PASS** (`No broken requirements found.`)
- `pytest -v tests/test_dependencies.py`: **PASS** (`14 passed in 3.52s` — 1 venv isolation check + 13 package import checks).

#### Reusable Agentic AI Concepts
- **REUSABLE AGENTIC AI CONCEPT – Reproducible Agent Runtime Environment**: Agentic frameworks (`langchain`, `langgraph`) evolve rapidly. Pairing a project-local `.venv` with a version-bounded `requirements.txt` and an automated import-smoke test (`test_dependencies.py`) is directly reusable for AI coding agents, RAG pipelines, and multi-agent research assistants.

#### Learning Outcomes
- How to create and activate a Python virtual environment on Windows PowerShell.
- Why `requirements.txt` and `pip check` prevent "works on my machine" dependency drift.

---

### Module 1.4 – Local LLM Configuration

#### Module Objective
Centralize environment-driven configuration (`config.py`) and build a reusable local LLM abstraction (`llm.py`) using LangChain's `ChatOllama` connected to `qwen2.5:3b` via Ollama, complete with health checks and timeout/error handling.

#### Technologies Used
- `pydantic-settings` (`BaseSettings`) & `python-dotenv`
- `langchain-ollama` (`ChatOllama`)
- `httpx` (for lightweight Ollama `/api/tags` health probing)
- Ollama (`qwen2.5:3b`)

#### Architecture
`backend/.env` → `app/config.py` (`Settings`, `get_settings()`) → `app/llm.py` (`create_chat_model()`, `check_ollama_health()`, `run_test_inference()`). No other module hardcodes model names or URLs.

#### Implementation Process
1. Created `backend/.env.example` (template without secrets) and `backend/.env` (local settings).
2. Implemented `Settings` in `backend/app/config.py` with Pydantic validators for `ollama_base_url`, `ollama_model`, `ollama_temperature`, and `ollama_timeout_seconds`.
3. Implemented `backend/app/llm.py` with custom exception hierarchy (`LLMConnectionError`, `LLMModelNotFoundError`, `LLMInferenceError`), `create_chat_model()`, `check_ollama_health()`, and `run_test_inference()`.
4. Added `backend/pyproject.toml` (`pythonpath = ["."]`) and `backend/tests/test_llm.py` covering unit, mock, and live Ollama integration tests.

#### Important Code
- `backend/app/config.py`: `Settings`, `get_settings()`
- `backend/app/llm.py`: `create_chat_model()`, `check_ollama_health()`, `run_test_inference()`

#### Technical Concepts
- **What is an LLM?** A Large Language Model trained on massive text corpora to understand instructions, classify text, extract structured information, and generate human-like responses.
- **What is Ollama?** A local model runner that packages quantized open-weight LLMs and exposes a local REST API (`http://localhost:11434`) so applications can run inference without cloud APIs.
- **What is Qwen 2.5:3B?** Alibaba's 3-billion-parameter Qwen 2.5 instruction-tuned model—compact enough (~1.9 GB) to run on consumer laptops while strong at classification, extraction, and drafting.
- **What is LangChain & `ChatOllama`?** LangChain provides a unified `BaseChatModel` interface across LLM providers. `ChatOllama` is LangChain's adapter that translates Python `invoke()` calls into HTTP requests to Ollama's `/api/chat` endpoint.
- **Why Local Inference & Its Limitations**: Zero API cost, complete email privacy (no data leaves the machine), and offline capability. Trade-offs include higher latency on CPU-bound laptops, RAM pressure (1.54 GB free RAM observed in Module 1.1), and smaller context/reasoning capacity compared to 70B+ cloud models.

#### Engineering Decisions
- **Centralized `Settings` with `@lru_cache`**: Ensures `.env` is parsed and validated once at startup rather than re-read on every request.
- **Separate `check_ollama_health()` from `create_chat_model()`**: `ChatOllama(...)` is lazy—it doesn't fail until `invoke()` is called. Probing `/api/tags` lets us distinguish "server down" from "model missing" before running inference.

#### Commands Executed
```powershell
.\.venv\Scripts\pytest.exe -v tests/test_llm.py
```

#### Errors Encountered
1. `ModuleNotFoundError: No module named 'app'` when running `.\.venv\Scripts\pytest.exe`.
2. `PytestReturnNotNoneWarning` because `test_inference` imported from `app.llm` started with `test_`, causing pytest to collect it as a test.

#### Debugging Process
1. Running `pytest.exe` directly doesn't add the CWD to `sys.path` unless configured.
2. Pytest collects any callable starting with `test_` in a test file namespace.

#### Solutions
1. Added `backend/pyproject.toml` with `pythonpath = ["."]`.
2. Renamed `test_inference` to `run_test_inference` in `app/llm.py` and `tests/test_llm.py`.

#### Testing
Executed `pytest -v tests/test_llm.py`: **13 passed in 8.40s** (0 warnings), covering:
- Unit tests: default settings, 4 invalid-config cases (`ValidationError`), `ChatOllama` factory, empty prompt rejection.
- Mock-based tests: unreachable server (`LLMConnectionError`), missing model (`LLMModelNotFoundError`), timeout (`LLMInferenceError`), empty response (`LLMInferenceError`).
- Live integration tests: real Ollama `/api/tags` check (`qwen2.5:3b` present) and real `qwen2.5:3b` inference via `ChatOllama`.

#### Reusable Agentic AI Concepts
- **REUSABLE AGENTIC AI CONCEPT – Centralized LLM Abstraction Layer**: Wrapping model instantiation, health probing, and exception normalization in `config.py` + `llm.py` means agents never import provider SDKs directly. In **AI Research Assistants**, **Coding Agents**, or **Cybersecurity Agents**, swapping `qwen2.5:3b` for another local model requires changing one `.env` variable without touching agent graphs.

#### Learning Outcomes
- How `pydantic-settings` validates environment configuration at startup.
- How `ChatOllama` communicates with Ollama's local HTTP server.
- Why separating unit, mock, and live integration tests gives fast feedback and real confidence.

---

### Module 1.5 – FastAPI Backend Foundation

#### Module Objective
Create the FastAPI application entry point (`backend/app/main.py`) with `GET /` and `GET /health` endpoints, CORS middleware for the local React frontend, structured logging, and safe global exception handling.

#### Technologies Used
- `fastapi` (`0.165.2`)
- `uvicorn` (`0.55.0`)
- `CORSMiddleware` (Starlette/FastAPI)
- Python `logging`

#### Architecture
`React Frontend (:5173)` → `FastAPI + Uvicorn (:8000)` → `app/main.py` (routes + CORS + error handling) → `app/config.py` & `app/llm.py` (`check_ollama_health`).

#### Implementation Process
1. Initialized `FastAPI(title=..., description=..., version="0.1.0")` in `backend/app/main.py`.
2. Configured `logging.basicConfig(...)` driven by `settings.log_level`.
3. Added `CORSMiddleware` allowing `settings.cors_origins_list` (`http://localhost:5173`, `http://127.0.0.1:5173`).
4. Added a global `@app.exception_handler(Exception)` to log tracebacks server-side while returning a clean `500` JSON payload.
5. Implemented `GET /` and `GET /health`, where `/health` probes live Ollama connectivity rather than assuming health from static config.
6. Created `backend/tests/test_api.py` covering unit, mock, CORS, Swagger `/docs`, `404`, and live Ollama `/health` integration tests.

#### Important Code
- `backend/app/main.py`: `app`, `unhandled_exception_handler()`, `read_root()`, `health_check()`

#### Technical Concepts
- **What is an API & REST Endpoints?** An API (Application Programming Interface) is a contract between software components. REST endpoints expose resources over HTTP methods (`GET`, `POST`, etc.) and JSON payloads (e.g., `GET /health`).
- **What is FastAPI?** A modern, type-hint-driven Python web framework built on Starlette and Pydantic that automatically validates inputs/outputs and generates interactive Swagger documentation (`/docs`).
- **What is Uvicorn?** A fast ASGI (Asynchronous Server Gateway Interface) server that listens on a TCP port (`8000`) and passes HTTP requests to FastAPI.
- **What is CORS?** Cross-Origin Resource Sharing is a browser security policy. Because Vite runs on `:5173` and FastAPI runs on `:8000` (different origins), the backend must explicitly send `Access-Control-Allow-Origin` headers for `http://localhost:5173`.
- **Why Separate API Endpoints from Business Logic?** Keeping `main.py` thin (HTTP routing only) and delegating LLM/email logic to `llm.py` and `services/` makes business logic testable without HTTP overhead and reusable across CLI tools or background workers.

#### Engineering Decisions
- **`/health` distinguishes `healthy` vs `degraded`**: Returning `"status": "degraded"` with `"application": "running"` and `"llm_reachable": false` when Ollama is offline gives the frontend (and operators) accurate diagnostics instead of a misleading `"healthy"`.

#### Commands Executed
```powershell
.\.venv\Scripts\pytest.exe -v tests/test_api.py
```

#### Errors Encountered
None.

#### Debugging Process
Not applicable.

#### Solutions
Not applicable.

#### Testing
Executed `pytest -v tests/test_api.py`: **7 passed in 4.26s**:
- `test_root_endpoint`: **PASS**
- `test_health_endpoint_healthy_mock`: **PASS** (Mock-based)
- `test_health_endpoint_degraded_when_ollama_down_mock`: **PASS** (Mock-based)
- `test_swagger_docs_and_openapi_schema`: **PASS** (Swagger `/docs` & `/openapi.json`)
- `test_invalid_route_returns_404`: **PASS** (Negative test)
- `test_cors_headers_for_local_react`: **PASS** (CORS preflight `OPTIONS`)
- `test_health_endpoint_live_ollama`: **PASS** (Live Ollama integration)

#### Reusable Agentic AI Concepts
- **REUSABLE AGENTIC AI CONCEPT – Health-Aware AI Service Gateway**: Separating API liveness (`application: running`) from downstream model/tool readiness (`llm_reachable`, `llm_model_available`) is essential in AI coding agents, RAG backends, and cybersecurity investigation APIs so frontends can surface actionable diagnostics when local models or vector stores are offline.

#### Learning Outcomes
- How FastAPI, Uvicorn, CORS, and OpenAPI/Swagger work together.
- Why honest health checks must probe downstream dependencies rather than reading static config.

---

### Module 1.6 – React Frontend Foundation

#### Module Objective
Build a clean, modular React + Vite dashboard shell (`frontend/`) that connects to the FastAPI backend via a reusable API client, displays live backend and Ollama LLM status, and handles `loading`, `connected`, `degraded`, and `error` (offline) states cleanly.

#### Technologies Used
- React (`19.0.0`) & React DOM (`19.0.0`)
- Vite (`6.4.6`) & `@vitejs/plugin-react`
- Vanilla CSS (`frontend/src/index.css`)

#### Architecture
`DashboardPage` → `useBackendStatus()` hook (`loading` / `connected` / `degraded` / `error`) → `services/api.js` (`fetchRootStatus`, `fetchHealthStatus`) → FastAPI (`:8000`) → `SystemStatusCard` & `StatusBadge`.

#### Implementation Process
1. Configured `frontend/package.json`, `frontend/vite.config.js`, `frontend/index.html`, and `frontend/.env.example`.
2. Installed npm packages (`65` packages, `0` vulnerabilities).
3. Created `frontend/src/services/api.js` with `AbortController` timeout handling (`8000 ms`) and `VITE_API_BASE_URL` configuration.
4. Created `frontend/src/hooks/useBackendStatus.js` to manage `loading`, `connected`, `degraded`, and `error` states and manual refresh.
5. Created `StatusBadge.jsx`, `SystemStatusCard.jsx`, `DashboardPage.jsx`, `App.jsx`, `main.jsx`, and responsive styling in `index.css`.
6. Verified production build (`npm run build`), Vite dev server HTTP responses (`/` and `/src/main.jsx`), and live FastAPI CORS responses.

#### Important Code
- `frontend/src/services/api.js`: `requestJson()`, `fetchRootStatus()`, `fetchHealthStatus()`
- `frontend/src/hooks/useBackendStatus.js`: `useBackendStatus()`
- `frontend/src/components/SystemStatusCard.jsx`, `frontend/src/components/StatusBadge.jsx`, `frontend/src/pages/DashboardPage.jsx`

#### Technical Concepts
- **What is React?** A declarative, component-based UI library where interfaces are composed from small, reusable functions (`StatusBadge`, `SystemStatusCard`) driven by state.
- **What is Vite?** A fast frontend build tool and dev server that serves native ES modules during development and bundles optimized static assets (`dist/`) for production.
- **What is Component-Based Architecture & Separation of Concerns?** Splitting HTTP transport (`services/api.js`), state management (`hooks/useBackendStatus.js`), and presentation (`components/`) keeps UI components clean and makes API logic reusable.
- **How Frontend-Backend Communication Works**: The browser fetches JSON from `http://localhost:8000/` and `/health` using `fetch()`, authorized by FastAPI's `CORSMiddleware`.

#### Engineering Decisions
- **Zero extra UI/HTTP libraries**: Native `fetch` + `AbortController` and clean CSS variables avoid unnecessary dependencies in Phase 1.
- **No premature inbox UI**: Strictly limited the dashboard to system & LLM connectivity per Phase 1 boundaries.

#### Commands Executed
```powershell
cd frontend
npm install
npm run build
npm run dev -- --port 5173
curl.exe -s http://localhost:5173/
curl.exe -s http://localhost:5173/src/main.jsx
curl.exe -s -i -H "Origin: http://localhost:5173" http://127.0.0.1:8000/health
```

#### Errors Encountered
- Automated Chrome browser verification could not attach because Chrome remote debugging (`DevToolsActivePort`) was not enabled on the host.

#### Debugging Process
Diagnosed as an environment/browser-flag limitation rather than an application defect; switched to alternative verification (`vite build`, live Vite HTTP `/`, transpiled `/src/main.jsx`, and live FastAPI CORS verification).

#### Solutions
Documented the limitation honestly and provided manual browser verification instructions in Section 7.

#### Testing
- `npm run build`: **PASS** (`34 modules transformed`, `dist/` built in `1.64s`).
- Live Vite HTTP check (`http://localhost:5173/` and `/src/main.jsx`): **PASS** (`HTTP 200` with valid React entry module).
- Live FastAPI + CORS check (`Origin: http://localhost:5173`): **PASS** (`access-control-allow-origin: http://localhost:5173`, `status: healthy`).
- Graphical Chrome rendering & interactive UI click-through: **NOT VERIFIED** (requires manual browser check or enabling `chrome://inspect/#remote-debugging`).

#### Reusable Agentic AI Concepts
- **REUSABLE AGENTIC AI CONCEPT – Decoupled React + FastAPI Control Plane**: This exact `services/api.js` + `hooks/` + `components/` + FastAPI pattern can be reused directly for **AI Chatbots** (streaming/status), **AI Research Assistants** (progress & citation panels), **Code Review Systems** (diff & approval UI), and **Cybersecurity Dashboards** (alert triage & human-in-the-loop sign-off).

#### Learning Outcomes
- How React, Vite, custom hooks, and `fetch` + CORS connect a browser UI to a Python FastAPI backend.

---

### Module 1.7 – Git and Configuration Management

#### Module Objective
Initialize a dedicated Git repository inside the MailMind AI project directory, configure `.gitignore` rules to exclude secrets, virtual environments, local databases, and `node_modules`, and verify no sensitive data is tracked.

#### Technologies Used
- Git (`2.43.0.windows.1`)
- `.gitignore` & `.env.example`

#### Architecture
Repository-level (`/.gitignore`) and backend-level (`/backend/.gitignore`) exclusion rules protect secrets and generated artifacts while keeping source code and `.env.example` templates trackable.

#### Implementation Process
1. Created root `.gitignore` and `backend/.gitignore`.
2. Ran `git init` inside the MailMind AI project directory (leaving the unrelated parent Git repo untouched).
3. Verified `git check-ignore -v` on `backend/.env`, `backend/.venv`, `credentials.json`, `mailmind.db`, `frontend/node_modules`, and `frontend/dist`.
4. Verified `git status -u --short` lists only source, config templates, and documentation.

#### Important Code
- `.gitignore`
- `backend/.gitignore`
- `backend/.env.example`, `frontend/.env.example`

#### Technical Concepts
- **What is Git & Version Control?** Git tracks changes to source code over time, enabling safe experimentation, rollbacks, and collaboration.
- **What is `.gitignore`?** A pattern file telling Git which files (secrets, `.venv`, `node_modules`, `.db`) must never be committed.
- **What are Environment Variables & Why Never Hardcode Secrets?** Environment variables (`.env`) separate configuration and credentials from source code so passwords/API keys never leak into Git history.

#### Engineering Decisions
- **Dedicated `git init` in project root**: Prevented `git` commands from walking up to an unrelated Git repository in `C:\Users\kaart`.

#### Commands Executed
```powershell
git init
git status -u --short
git check-ignore -v backend/.env backend/.venv credentials.json mailmind.db frontend/node_modules frontend/dist
```

#### Errors Encountered
None.

#### Debugging Process
Not applicable.

#### Solutions
Not applicable.

#### Testing
- `git check-ignore -v`: **PASS** (all 6 sensitive/generated paths matched `.gitignore` rules).
- `git status -u --short`: **PASS** (`backend/.env`, `backend/.venv`, `frontend/node_modules`, `frontend/dist` excluded; source files trackable).

#### Reusable Agentic AI Concepts
- **REUSABLE AGENTIC AI CONCEPT – Secret-Safe Agentic Configuration**: Every Agentic AI system that touches external tools (email IMAP, GitHub tokens, SIEM APIs) must pair `.env.example` templates with `.gitignore` rules so credentials are never leaked in version control.

#### Learning Outcomes
- How to initialize an isolated Git repository and verify `.gitignore` exclusions with `git check-ignore`.

---

## 4. Reusable Engineering Knowledge

Each foundational practice from Phase 1 applies directly across other Agentic AI systems:

1. **Python Virtual Environments & Dependency Management (`venv` + `requirements.txt`)**:
   - *AI Research Assistant*: Isolates scraping/PDF libraries (`pypdf`, `httpx`) from system Python.
   - *AI Coding Agent*: Keeps `langgraph` and AST/linter tools pinned per project.
2. **Centralized LLM Abstraction (`config.py` + `llm.py`) & Local Inference (`Ollama` + `qwen2.5:3b`)**:
   - *Cybersecurity Investigation Agent*: Runs log triage locally so sensitive incident logs never leave the network.
   - *AI Coding Agent*: Swaps local models via `.env` without modifying LangGraph agent nodes.
3. **LangGraph Stateful Orchestration (Prepared in `backend/app/agents/`)**:
   - *What it is*: LangGraph models agent workflows as directed graphs with shared typed state, nodes (LLM/tool steps), and conditional edges (routing/retry/human-approval loops).
   - *AI Research Assistant*: Cycles between search → read → critique → synthesize nodes.
   - *Cybersecurity Agent*: Routes alerts between enrichment → severity scoring → human escalation nodes.
4. **API Architecture (`FastAPI` + `Uvicorn`) & Frontend-Backend Separation (`React` + `Vite`)**:
   - *AI Chatbot / RAG System*: Exposes `/health` and query endpoints while React renders citations and status.
   - *Code Review Agent*: FastAPI runs repo analysis while React renders diffs and approval buttons.
5. **Environment Configuration, Logging, Error Handling & Testing (`pydantic-settings`, `pytest`)**:
   - *All Agentic AI Systems*: Structured startup validation, safe error boundaries, and separating fast unit/mock tests from live LLM integration tests prevent silent failures.
6. **Git & Secret Exclusion (`.gitignore` + `.env.example`)**:
   - *All Agentic AI Systems*: Protects OAuth tokens, IMAP passwords, and local SQLite databases from accidental commits.

---

## 5. Error and Debugging Journal

| Module | Error | Root Cause | Solution | Verification |
|---|---|---|---|---|
| 1.1 | *No errors encountered* | — | — | All environment checks passed (with 1 low-free-RAM warning). |
| 1.4 | `ModuleNotFoundError: No module named 'app'` | Running `.venv\Scripts\pytest.exe` directly does not add `backend/` to `sys.path` | Added `backend/pyproject.toml` with `pythonpath = ["."]` | `pytest -v tests/test_llm.py` collected and ran cleanly |
| 1.4 | `PytestReturnNotNoneWarning` on `test_inference` | Importing a helper named `test_inference` into `test_llm.py` caused pytest to collect it as a test | Renamed helper to `run_test_inference` | `13 passed in 8.40s` with 0 warnings |
| 1.6 | Browser subagent failed to attach to Chrome (`DevToolsActivePort` ENOENT) | Chrome remote debugging was not enabled on the host | Used alternative verification (`vite build`, live Vite HTTP, live FastAPI + CORS) and documented manual browser check | `vite build` + live HTTP `200` checks passed |

---

## 6. Testing Report

| Test Name | Purpose | Execution Command | Expected Result | Actual Result | Status | Remarks |
|---|---|---|---|---|---|---|
| Env: Runtime & Tooling Check | Verify Python, pip, Node, npm, Git, VS Code, Ollama | `python --version; pip --version; node --version; npm --version; git --version; code --version; ollama --version` | All tools installed and callable | Python 3.11.4, pip 24.3.1, Node v25.8.2, npm 11.11.1, Git 2.43.0, VS Code 1.149.0, Ollama 0.40.21 | PASS | Live command output |
| Env: `qwen2.5:3b` & Ollama API | Verify model weights and HTTP server | `ollama list` and `Invoke-RestMethod http://localhost:11434/api/tags` | `qwen2.5:3b` listed and API returns 200 | `qwen2.5:3b` (1.9 GB) listed; API returned `qwen2.5:3b` | PASS | Live check |
| Env: System Resources | Verify CPU, RAM, Disk | `Get-CimInstance Win32_OperatingSystem` / `Win32_Processor` / `Get-PSDrive C` | Sufficient CPU, disk, and RAM | Ryzen 5 5600H (12 cores), 69.6 GB free disk, 13.86 GB RAM (1.54 GB free) | WARNING | Close unused apps during heavy LLM inference |
| Structure: Directory Tree | Verify all Phase 1 directories exist | `Get-ChildItem -Recurse -Directory` | 16 backend/frontend/docs directories present | All 16 directories created and verified | PASS | No premature placeholder files |
| Env: Venv & Dependency Check | Verify `.venv` activation, `pip check`, and 13 package imports | `pytest -v tests/test_dependencies.py` | All 14 tests pass, 0 broken requirements | `14 passed in 3.52s`, `No broken requirements found.` | PASS | Unit test |
| LLM: Config & Error Handling | Unit + mock tests for `Settings`, unreachable server, missing model, timeout | `pytest -v tests/test_llm.py -m "not integration"` | All 11 unit/mock tests pass | 11/11 unit & mock tests passed | PASS | Unit & Mock-based tests |
| LLM: Live Ollama & Qwen 2.5:3B | Real `/api/tags` check and `ChatOllama.invoke()` inference | `pytest -v tests/test_llm.py -m integration` | `qwen2.5:3b` reachable and returns non-empty text | 2/2 integration tests passed (`13 passed in 8.40s` total) | PASS | Live integration test |
| API: FastAPI Endpoints & CORS | Verify `/`, `/health` (mock & live), `/docs`, `404`, and CORS | `pytest -v tests/test_api.py` | All 7 API tests pass | `7 passed in 4.26s` | PASS | Unit, Mock & Live integration |
| Full Backend Suite | Run all Phase 1 backend tests together | `pytest -v` (in `backend/`) | All 34 tests pass | `34 passed in 10.76s` | PASS | Unit + Mock + Live Ollama integration |
| Live Ollama Inference Timing | Direct `qwen2.5:3b` inference via LangChain | `python -c "... run_test_inference(...)"` | Non-empty response from `qwen2.5:3b` | `'MailMind AI is ready for use.'` in `11.90s` | PASS | Live service test |
| Frontend: Production Build | Bundle React + Vite app | `npm run build` (in `frontend/`) | Clean production bundle in `dist/` | `34 modules transformed`, built in `1.64s` | PASS | Build verification |
| Frontend: Live Dev & CORS | Verify Vite HTTP & FastAPI CORS | `curl.exe` to `:5173/` & `:8000/health` | HTTP `200` + `Access-Control-Allow-Origin` | HTTP `200` on Vite & FastAPI + CORS header present | PASS | Live service test |
| Frontend: Graphical Browser UI | Visual rendering, loading & offline UI states | Chrome DevTools (`browser` subagent) | Visual verification in Chrome | `DevToolsActivePort` unavailable on host | NOT VERIFIED | Manual browser check required |
| Git & Secret Exclusion | Verify dedicated repo & `.gitignore` | `git check-ignore -v ...` & `git status -u` | `.env`, `.venv`, `node_modules`, `.db` ignored | All sensitive/generated paths ignored | PASS | Automated Git check |

---

## 7. Project Execution Guide

### 1. Start Ollama (Local LLM)
```powershell
ollama list   # Confirm qwen2.5:3b is available
```

### 2. Backend Setup & Startup
```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```
- API Root: `http://127.0.0.1:8000/`
- Health Check: `http://127.0.0.1:8000/health`
- Swagger Docs: `http://127.0.0.1:8000/docs`

### 3. Frontend Setup & Startup
```powershell
cd frontend
npm install
npm run dev -- --port 5173
```
- Open `http://localhost:5173/` in your browser to manually verify the `Connected` state, then stop Uvicorn and click **Refresh** to verify the `Offline` / `Backend Unavailable` error state.

### 4. Run Automated Backend Tests
```powershell
cd backend
.\.venv\Scripts\pytest.exe -v
```

### 5. Troubleshooting
- **Ollama unreachable (`/health` shows `degraded`)**: Ensure the Ollama desktop app or `ollama serve` is running on port `11434`.
- **Low Free RAM**: Close unused browser tabs/apps if `qwen2.5:3b` inference slows down (`1.54 GB` free RAM was observed during initial inspection).
- **PowerShell activation blocked**: Run `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` if `Activate.ps1` is blocked by Windows policy.

---

## 8. Phase Completion Status

| Module | Title | Status |
|---|---|---|
| 1.1 | Existing Environment Inspection | **Completed** |
| 1.2 | Project Architecture and Directory Structure | **Completed** |
| 1.3 | Python Backend Environment | **Completed** |
| 1.4 | Local LLM Configuration | **Completed** |
| 1.5 | FastAPI Backend Foundation | **Completed** |
| 1.6 | React Frontend Foundation | **Completed** *(graphical browser check pending manual verification)* |
| 1.7 | Git and Configuration Management | **Completed** |
| 2.1 | Email Provider Configuration & Validation | **Completed** |
| 2.2 | Secure Email Exceptions & Schemas | **Completed** |
| 2.3 | IMAP Connection Service | **Completed** |
| 2.4 | SMTP Connection Service | **Completed** |
| 2.5 | Email Account Management | **Completed** |
| 2.6 | FastAPI Email Integration | **Completed** |
| 2.7 | React Email Connection Interface | **Completed** |

---

## 9. Phase 2 – Email Connectivity & Authentication

### Module 2.1 – Email Provider Configuration & Validation

#### Module Objective
Establish a configurable, provider-aware email connectivity foundation. The user can select Gmail, Outlook / Microsoft 365, Yahoo Mail, or a custom IMAP/SMTP provider. Provider hostnames, ports, and security modes are defined as defaults only and must be verified against official provider documentation before production use.

#### Technologies Used
- Python `dataclasses` (frozen provider config)
- Pydantic v2 (request/response schemas, email validation)
- Existing `backend/app/services/` and `backend/app/schemas/` directories

#### Architecture
`api/email_routes.py` → `services/email/email_account_service.py` → `services/email/email_config.py` (provider defaults) + `services/email/email_exceptions.py` (typed errors) → `schemas/email_account.py` (Pydantic request/response).

#### Implementation Process
1. Created `backend/app/services/email/__init__.py` — package marker + public exception exports.
2. Created `backend/app/services/email/email_exceptions.py` — credential-safe exception hierarchy (`EmailError` base with `to_dict()` that redacts `password`/`credential`/`secret`/`token` from details).
3. Created `backend/app/services/email/email_config.py` — `IMAPSettings`, `SMTPSettings`, `EmailProviderConfig` dataclasses; built-in Gmail/Outlook/Yahoo/custom defaults; `get_provider_config()` and `list_providers()`.
4. Created `backend/app/schemas/email_account.py` — Pydantic schemas (`EmailAccountConfigureRequest`, `EmailAccountConfigureResponse`, `EmailConnectionStatus`, `DisconnectResponse`, `ProviderInfo`). Email validated via regex (no new dependency). Password accepted on input, never echoed on output.
5. Created `backend/app/schemas/email.py` — `FolderInfo`, `EmailMetadata`, `InboxListResponse`.
6. Created `backend/tests/test_email_config.py` — 8 unit tests (provider metadata non-sensitive, defaults per provider, custom blanks, unsupported provider error, case-insensitivity, registry non-empty).

#### Important Code
- `email_config.py:list_providers()` — returns only non-sensitive metadata for the frontend.
- `email_account.py:EmailAccountConfigureRequest.password` — `Optional[str]`; present on request schemas, absent from all response schemas.

#### Technical Concepts
- **Provider defaults are not guarantees**: A correct IMAP hostname does not imply authentication will work (app passwords, OAuth2, tenant policies, etc.).
- **Credential-minimal schema design**: Request schemas carry passwords; response schemas never do. This prevents accidental credential leakage through API responses.

#### Engineering Decisions
- **No new Python dependencies** for Phase 2 beyond those already in `requirements.txt` (imap-tools, pydantic, python-dotenv, httpx all present). Email validation uses a regex rather than adding `email-validator`.
- **In-memory account only** for Phase 2: passwords are held in RAM during the session and never written to disk. This avoids inventing an encryption system. Documented limitation: credentials do not survive a backend restart.
- **Case-insensitive provider lookup** for robustness.

#### Security Considerations
- Passwords never logged, never returned in API responses, never persisted to disk (Phase 2).
- `EmailError.to_dict()` redacts sensitive keys from `details` before any serialization.
- `.env` already gitignored; `.env.example` templates provided.

#### Common Errors
- `EmailConfigurationError` / code `unsupported_provider` when an unknown provider key is supplied.

#### How the Module Is Tested
`pytest -v tests/test_email_config.py` — 8 passed, pure unit tests, no network, no credentials.

#### Reusability
The provider-config + exception + schema pattern transfers to any Agentic AI system that must connect to external services (e.g., a cybersecurity agent connecting to a SIEM, or a research agent connecting to an archive API).

#### Verification
- `pytest -v tests/test_email_config.py`: **8 passed**.
- Full backend regression (`pytest -q`): **42 passed** (34 Phase 1 + 8 Phase 2 Module 1).

### Module 2.2 – Secure Email Exceptions & Schemas
Consolidated with Module 2.1 above; see `email_exceptions.py`, `schemas/email_account.py`, and `schemas/email.py`.

### Module 2.3 – IMAP Connection Service

#### Module Objective
Provide a reusable, secure IMAP connection and mailbox-access service built on the already-approved `imap-tools` dependency. Handles connection, authentication, folder listing, inbox selection, and lightweight recent-message metadata retrieval. No email bodies, categorization, or AI analysis occur in this phase.

#### Technologies Used
- `imap-tools` (`MailBox`) — already in `backend/requirements.txt`
- Python `socket`, `ssl`, `logging`

#### Architecture
`email_account_service.py` → `IMAPService` → `imap_tools.MailBox` → remote IMAP server.

#### Implementation Process
1. Created `backend/app/services/email/imap_service.py`.
2. `IMAPService.__init__` accepts email, password, host, port, security mode, timeout, username — all held in memory only.
3. `connect()` builds `MailBox(host, port, timeout)`, calls `login(...)`, and maps transport errors to typed exceptions (`DNSResolutionError`, `TLSConnectionError`, `ConnectionTimeoutError`, `EmailAuthenticationError`, `IMAPConnectionError`).
4. `disconnect()` calls `logout()` in a `finally`-safe cleanup that never raises.
5. `list_folders()` returns `FolderInfo` entries; `select_folder(name)` selects a mailbox; `fetch_recent(limit)` and `get_message_metadata(uid)` return `EmailMetadata` (headers only, no bodies).

#### Important Code
- `connect()` exception mapping — every failure path becomes a typed, credential-free exception.
- `_message_to_metadata()` — extracts `uid`, `message_id` (from headers), sender (`from_`), recipient, subject, date, read flag from `MailMessage`.

#### Technical Concepts
- **UIDs are stable, sequence numbers are not**: Metadata is keyed by IMAP UID.
- **Headers only**: `fetch()` is used without downloading bodies, keeping Phase 2 lightweight.

#### Engineering Decisions
- **imap-tools** used instead of raw `imaplib` because it is already a declared dependency and simplifies UID/folder handling.
- **Timeouts** on both construction and login to avoid hanging.

#### Security Considerations
- Password held in `_password` (private attribute), never logged.
- SSL/TLS enforced by port (993) and certificate validation is NOT disabled.

#### Common Errors
- `MailboxLoginError` → `EmailAuthenticationError` (invalid app password).
- `socket.gaierror` → `DNSResolutionError` (bad hostname).
- Unknown folder → `MailboxUnavailableError`.

#### How the Module Is Tested
`pytest -v tests/test_imap_service.py` — 15 passed, fully mocked `MailBox`.

#### Verification
- `pytest -v tests/test_imap_service.py`: **15 passed**.
- Full backend regression: **82 passed** (34 Phase 1 + 48 Phase 2).

### Module 2.4 – SMTP Connection Service

#### Module Objective
Provide a reusable, secure SMTP connection and authentication service using Python's standard-library `smtplib`. Supports SSL and STARTTLS, and offers a safe connectivity test (NOOP only) that never sends an email.

#### Technologies Used
- `smtplib`, `ssl`, `socket`, `logging` (all standard library)

#### Architecture
`email_account_service.py` → `SMTPService` → `smtplib.SMTP`/`SMTP_SSL` → remote SMTP server.

#### Implementation Process
1. Created `backend/app/services/email/smtp_service.py`.
2. `connect()` uses `SMTP_SSL` for SSL mode, or plain `SMTP` + `starttls()` for STARTTLS mode, with `ssl.create_default_context()` for certificate validation.
3. `authenticate()` calls `login(...)`, mapping `SMTPAuthenticationError` to `EmailAuthenticationError`.
4. `test_connection()` performs connect + authenticate + `noop()` — verifies reachability and credentials without submitting any message.
5. `disconnect()` calls `quit()` in cleanup-safe fashion.

#### Important Code
- `test_connection()` — the only SMTP action exposed in Phase 2; deliberately excludes `sendmail`/`send_message`.

#### Technical Concepts
- **Distinguish connection, authentication, submission**: Phase 2 only verifies the first two. Message submission (actual sending) is a Phase 3+ capability requiring explicit user authorization.

#### Engineering Decisions
- **Standard library only** for SMTP (no new dependency).
- **`ssl.create_default_context()`** ensures certificate validation is enabled.

#### Security Considerations
- Password held in memory only, never logged.
- No email is ever sent during `test_connection()` (NOOP only).

#### Common Errors
- `SMTPAuthenticationError` → `EmailAuthenticationError`.
- `socket.gaierror` → `DNSResolutionError`; `ssl.SSLError` → `TLSConnectionError`.

#### How the Module Is Tested
`pytest -v tests/test_smtp_service.py` — 12 passed, fully mocked `smtplib`.

#### Verification
- `pytest -v tests/test_smtp_service.py`: **12 passed**.
- Full backend regression: **82 passed**.

### Module 2.5 – Email Account Management

#### Module Objective
Orchestrate IMAPService and SMTPService for a single configured account. Provides configure / test-imap / test-smtp / status / folders / inbox / disconnect through a module-level singleton consumed by FastAPI routes.

#### Technologies Used
- `app.services.email.imap_service.IMAPService`
- `app.services.email.smtp_service.SMTPService`
- `app.services.email.email_config.get_provider_config`

#### Architecture
`api/email_routes.py` → `email_account_service` (singleton) → `IMAPService` / `SMTPService`.

#### Implementation Process
1. Created `backend/app/services/email/email_account_service.py`.
2. `configure(request)` validates the provider, merges provider defaults with user overrides, stores the account in memory (password never written to disk), and returns a credential-free response.
3. `test_imap()` / `test_smtp()` create the corresponding service, connect/authenticate, and keep the live service attached to the singleton.
4. `get_status()` returns `EmailConnectionStatus` (no credentials).
5. `disconnect()` closes both services and clears every credential field from memory.

#### Important Code
- Module-level `email_account_service = EmailAccountService()` singleton (single-account Phase 2 design).
- All credential fields set to `None` on `disconnect()`.

#### Technical Concepts
- **In-memory-only credentials**: avoids inventing an encryption system for Phase 2; documented limitation that credentials do not survive a restart.

#### Engineering Decisions
- **Single account** for Phase 2; multi-account/multi-user deferred to later phases.
- **No disk persistence** of passwords — no encryption keys to manage or leak in this phase.

#### Security Considerations
- Password never appears in `get_status()` or any response.
- `disconnect()` explicitly zeroes credential references.

#### Common Errors
- `MissingCredentialsError` when no account is configured or password is absent.
- `IMAPConnectionError` ("not_connected") when folders/inbox requested before a successful IMAP test.

#### How the Module Is Tested
`pytest -v tests/test_email_connection.py` — 14 passed, mocked `IMAPService`/`SMTPService`.

#### Verification
- `pytest -v tests/test_email_connection.py`: **14 passed**.
- Full backend regression: **82 passed**.

### Module 2.6 – FastAPI Email Integration

#### Module Objective
Expose the email connectivity layer through clean, typed FastAPI routes consumed by the React dashboard.

#### Technologies Used
- FastAPI `APIRouter`, Pydantic v2 schemas, status codes

#### Architecture
`api/email_routes.py` → `email_account_service` singleton → `IMAPService`/`SMTPService`; centralized `EmailError` exception handler in `app/main.py`.

#### Implementation Process
1. Created `backend/app/api/__init__.py` and `backend/app/api/email_routes.py`.
2. Routes: `GET /api/email/providers`, `POST /api/email/configure`, `POST /api/email/test/imap`, `POST /api/email/test/smtp`, `GET /api/email/status`, `GET /api/email/folders`, `GET /api/email/inbox`, `GET /api/email/inbox/{uid}`, `DELETE /api/email/disconnect`.
3. Registered `email_router` in `app/main.py` via `app.include_router(email_router)`.
4. Added `@app.exception_handler(EmailError)` returning `exc.to_dict()` directly (credential-free), with status-code mapping (400/401/404).
5. Created `backend/tests/test_email_api.py` — 16 passed using TestClient + mocked service singleton.

#### Important Code
- `_handle_email_error` / exception handler maps typed errors to safe JSON; passwords never appear.
- Routes are thin (HTTP only); business logic stays in the service layer.

#### Security Considerations
- `EmailError.to_dict()` redacts `password`/`credential`/`secret`/`token` from `details`.
- No stack traces leak to clients.

#### Common Errors
- `message_not_found` → 404; `authentication_failed` → 401; config/validation errors → 400.

#### How the Module Is Tested
`pytest -v tests/test_email_api.py` — 16 passed.

#### Verification
- `pytest -v tests/test_email_api.py`: **16 passed**.
- Full backend regression: **98 passed** (34 Phase 1 + 48 Phase 2 services + 16 Phase 2 API).

### Module 2.7 – React Email Connection Interface

#### Module Objective
Add a minimal email connection UI to the existing React dashboard without redesigning it.

#### Technologies Used
- React 19, Vite, vanilla CSS (existing `index.css`)
- Existing `services/api.js` request client (extended with email functions)

#### Architecture
`EmailConnectionCard` → `useEmailConnection()` hook → `services/api.js` (email functions) → FastAPI `/api/email/*`.

#### Implementation Process
1. Extended `frontend/src/services/api.js` with `fetchProviders`, `configureAccount`, `testImap`, `testSmtp`, `fetchEmailStatus`, `fetchFolders`, `fetchInbox`, `disconnectAccount`. Enhanced `requestJson` to surface backend error messages/status.
2. Created `frontend/src/hooks/useEmailConnection.js` — providers/status/folders/inbox state, configure/test/disconnect actions, loading and error handling.
3. Created components: `EmailProviderSelector`, `EmailConfigurationForm`, `EmailConnectionStatus`, `ConnectionTestButton`, `EmailConnectionCard`.
4. Added email component styles to `frontend/src/index.css`.
5. Integrated `EmailConnectionCard` into `frontend/src/pages/DashboardPage.jsx`.

#### Important Code
- `useEmailConnection` — centralizes email state and actions, following the existing `useBackendStatus` pattern.
- `EmailConfigurationForm` — password field never echoed; validation messages; no browser storage of credentials.
- `requestJson` error handling surfaces `body.message` from 4xx responses.

#### Security Considerations
- No credentials in `localStorage`/`sessionStorage`.
- Password sent over HTTPS-only (local TLS) to backend; backend never returns it.
- Frontend never sees backend secrets.

#### Common Errors
- Backend 4xx errors surfaced as form/submit alerts.
- Loading states on configure and test buttons.

#### How the Module Is Tested
- `npm run build` — **PASS** (40 modules transformed).

#### Reusability
- Hook + component pattern transfers to other service-connection UIs in Agentic AI dashboards.

---



