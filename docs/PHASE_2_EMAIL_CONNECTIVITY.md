# MailMind AI – Phase 2: Email Connectivity

**Project:** MailMind AI — Agentic AI Smart Email Assistant  
**Phase:** 2 — Email Connectivity & Authentication Layer  
**Status:** Complete (all modules implemented, tested, documented)

> This document describes the email architecture, API endpoints, configuration, authentication, security model, and testing procedures for Phase 2. AI email intelligence (classification, summarization, LangGraph workflows, reply generation) is intentionally NOT part of this phase.

---

## 1. Architecture Overview

Phase 2 establishes a secure, local email connectivity layer using standard IMAP (receiving) and SMTP (sending) protocols. No cloud LLM APIs, no Gmail API, no Google Cloud Platform, and no paid services are used.

```
+-----------------------------------------------------------------------+
|                        React + Vite Frontend (:5173)                  |
|   (EmailConnectionCard: provider picker, config form, status, tests) |
+-----------------------------------+-----------------------------------+
                                    | HTTP / JSON (CORS)
                                    v
+-----------------------------------------------------------------------+
|                           FastAPI Backend (:8000)                     |
|   API Router: /api/email/*  -->  email_account_service (singleton)   |
+-------------------+-------------------------------+-------------------+
                    |                               |
          +---------v----------+        +-----------v-----------+
          |   IMAPService      |        |     SMTPService       |
          | (imap-tools MailBox)|       |  (smtplib SMTP/SMTP_SSL)|
          +---------+----------+        +-----------+-----------+
                    |                               |
                    v                               v
          IMAP server (:993 SSL)              SMTP server (:465/:587)
```

### Layer responsibilities
| Layer | Responsibility |
|-------|----------------|
| `api/email_routes.py` | HTTP routing, Pydantic validation, status codes |
| `services/email/email_account_service.py` | Account orchestration (configure / test / status / folders / inbox / disconnect) |
| `services/email/imap_service.py` | IMAP connect/auth/list folders/select inbox/fetch metadata |
| `services/email/smtp_service.py` | SMTP connect/auth/STARTTLS/NOOP connectivity test |
| `services/email/email_config.py` | Provider defaults (Gmail/Outlook/Yahoo/custom) |
| `services/email/email_exceptions.py` | Typed, credential-safe errors |
| `schemas/email_account.py`, `schemas/email.py` | Request/response schemas (no passwords on output) |

---

## 2. API Endpoints

All endpoints live under `/api/email` and are served by FastAPI on `:8000` (CORS-enabled for `http://localhost:5173`).

| Endpoint | Method | Purpose | Auth |
|----------|--------|---------|------|
| `/providers` | GET | List supported providers + non-sensitive config requirements | None |
| `/configure` | POST | Validate and configure an email account (in memory) | None |
| `/test/imap` | POST | Test IMAP connectivity & authentication | None |
| `/test/smtp` | POST | Test SMTP connectivity & authentication (NOOP only, no mail sent) | None |
| `/status` | GET | Connection status (no credentials) | None |
| `/folders` | GET | List IMAP mailbox folders | None |
| `/inbox` | GET | Recent inbox message metadata (headers only, `?limit=`) | None |
| `/inbox/{uid}` | GET | Metadata for one message by IMAP UID | None |
| `/disconnect` | DELETE | Close connections and clear credentials from memory | None |

### Example responses

`GET /providers`:
```json
[
  {
    "name": "gmail",
    "display_name": "Gmail",
    "imap_host": "imap.gmail.com",
    "imap_port": 993,
    "imap_security": "SSL",
    "smtp_host": "smtp.gmail.com",
    "smtp_port": 465,
    "smtp_security": "SSL",
    "requires_app_password": true,
    "notes": "..."
  }
]
```

`POST /configure` request (password accepted, never echoed):
```json
{
  "provider": "gmail",
  "email_address": "user@example.com",
  "password": "app-secret"
}
```

`GET /status` (no credentials):
```json
{
  "configured": true,
  "email_address": "user@example.com",
  "provider": "gmail",
  "imap_connected": true,
  "smtp_connected": true,
  "last_error": null
}
```

Error responses are typed and credential-free:
```json
{
  "error": "authentication_failed",
  "message": "IMAP authentication failed. Verify your username and password/app password.",
  "details": {}
}
```

---

## 3. Configuration & Authentication

### Provider defaults (Gmail / Outlook / Yahoo / Custom)

Defaults are provided for convenience only and must be verified against official provider documentation; a correct hostname does not guarantee authentication will work.

| Provider | IMAP host | IMAP port | IMAP security | SMTP host | SMTP port | SMTP security | App password |
|----------|-----------|-----------|---------------|-----------|-----------|---------------|--------------|
| Gmail | imap.gmail.com | 993 | SSL | smtp.gmail.com | 465 | SSL | Typically required |
| Outlook / Microsoft 365 | outlook.office365.com | 993 | SSL | smtp.office365.com | 587 | STARTTLS | Depends on tenant |
| Yahoo | imap.mail.yahoo.com | 993 | SSL | smtp.mail.yahoo.com | 465 | SSL | Typically required |
| Custom | (user-supplied) | (user-supplied) | SSL/STARTTLS | (user-supplied) | (user-supplied) | SSL/STARTTLS | No |

### Authentication rules
- Credentials are accepted via `POST /configure` and held in backend RAM only.
- Passwords are **never** returned in API responses, never logged, never written to disk (Phase 2 limitation).
- TLS is enforced; certificate validation is enabled (`ssl.create_default_context()`).
- Connection/authentication timeouts are configurable (default 30 s).
- Invalid email/host/port are rejected with typed `400` errors.

### Real-account connection notes
- **Gmail:** Enable IMAP in account settings. Use an App Password (requires 2-step verification on many accounts); a normal Google password will not always work. Do not use the Gmail API.
- **Outlook/Microsoft 365:** Authentication depends on account policies; some tenants require modern authentication (OAuth2).
- **Yahoo:** Typically requires an App Password; IMAP/SMTP access must be enabled in security settings.

---

## 4. Security Model

| Requirement | Implementation |
|-------------|----------------|
| No paid cloud LLM APIs | Phase 2 uses only IMAP/SMTP; no LLM calls at all |
| No Gmail API / Google Cloud | Standard IMAP/SMTP only |
| No hardcoded credentials | Provider hostnames/ports only; passwords via API input |
| No passwords in logs/responses | `EmailError.to_dict()` redacts sensitive keys; response schemas exclude password |
| TLS enforced | SSL (`SMTP_SSL`/IMAP 993) or `STARTTLS` with `create_default_context()` |
| Certificate validation | Enabled, never disabled |
| No automatic sending | SMTP test uses `NOOP` only; `sendmail`/`send_message` never invoked |
| Human-in-the-loop preserved | No email is sent without explicit user authorization (Phase 3+) |
| Credentials not persisted (Phase 2) | In-memory only; cleared on `/disconnect` or backend restart |
| Network exposure / authentication | No application auth; intended for **trusted local use only** (localhost). CORS restricted to `http://localhost:5173` but is **not** authentication. Do not expose the backend port to untrusted networks. |
| Custom host restrictions | Custom IMAP/SMTP hostnames validated for format (non-empty, no whitespace, max 253 chars). Any resolvable host/IP may be configured; no provider allow-list or SSRF restriction. |

---

## 5. Testing Strategy

Test categories:
- **Unit tests:** provider config, email/port/host validation, TLS config, credential redaction, exception mapping.
- **Mocked tests:** IMAP connect/auth/folders/fetch, SMTP connect/auth/STARTTLS/SSL/NOOP, account configure/test/status/disconnect, API routes (TestClient).
- **Live integration tests:** opt-in only (`-m integration`), require a real account; not run during normal `pytest`.

No real email credentials are required for the standard test suite. All IMAP/SMTP interactions are mocked with `unittest.mock`.

### Backend test files
- `backend/tests/test_email_config.py` — provider configuration (8 tests)
- `backend/tests/test_imap_service.py` — IMAP service (15 tests, mocked `MailBox`)
- `backend/tests/test_smtp_service.py` — SMTP service (15 tests, mocked `smtplib`)
- `backend/tests/test_email_connection.py` — account management (15 tests)
- `backend/tests/test_email_api.py` — FastAPI routes (16 tests, TestClient)

### Running tests
```powershell
cd backend
.\.venv\Scripts\pytest.exe -q           # all backend tests (unit + mocked, 98 passed)
.\.venv\Scripts\pytest.exe -q -m "not integration"   # exclude live integration tests
```

### Frontend verification
```powershell
cd frontend
npm run build                          # production build (PASS)
```

### Result summary (at completion)
- Backend: **99 passed** (34 Phase 1 regression + 65 Phase 2), 0 failures.
  - Unit tests: provider config (8), account management (14)
  - Mocked integration tests: IMAP service (15), SMTP service (12), API routes via TestClient (16)
  - Live integration tests: opt-in only (`-m integration`), not run against real accounts.
- Frontend production build: **PASS**.

---

## 6. Phase Boundary

Phase 2 deliberately does NOT implement:
- Email classification / categorization
- AI summarization or semantic analysis
- Embedding generation
- LangGraph agent workflows
- Automated reply generation or draft sending
- Multi-user / multi-account authentication

These belong to Phase 3+.

---

## 7. Getting Started (Backend)

```powershell
cd backend
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

API root: `http://127.0.0.1:8000/`  
Health: `http://127.0.0.1:8000/health`  
Email API: `http://127.0.0.1:8000/api/email/providers`  
Swagger docs: `http://127.0.0.1:8000/docs`

Ensure Ollama is running (`ollama list` shows `qwen2.5:3b`) for Phase 1 health checks; Phase 2 email functions do not require Ollama.

## 8. Getting Started (Frontend)

```powershell
cd frontend
npm install
npm run dev -- --port 5173
```

Open `http://localhost:5173/` and use the "Connect an email account" card.

---
