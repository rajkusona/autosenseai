# Implementation Plan: AutoSense AI Vehicle Diagnostic Assistant

**Branch**: `001-autosense-diagnostics` (retrospective; built on `main`) | **Date**: 2026-12-19 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `specs/001-autosense-diagnostics/spec.md`

## Summary

A local-first web app. A signed-in driver registers vehicles, runs diagnoses from symptoms and OBD-II codes, asks the
AI Mechanic follow-up questions, reviews history, and downloads PDF reports. Each diagnosis is built in layers: verified
reference data first, deterministic severity and safety rules second, and clearly labelled, capped AI hypotheses last. All
AI inference runs through a local Ollama server (default model `qwen2.5:3b`). No cloud AI service is used. The backend is a
FastAPI service on SQLite, and the frontend is a React 19 + TypeScript single-page app. Research decisions are in
[research.md](research.md).

## Technical Context

**Language/Version**: Python 3.12+ (developed on 3.14) for the backend; TypeScript with React 19 for the frontend

**Primary Dependencies**: FastAPI, Pydantic v2 and pydantic-settings, SQLAlchemy 2, httpx (Ollama client), ReportLab (PDF),
uvicorn (backend, `backend/requirements.txt`). React 19, Vite, Tailwind CSS 4, shadcn/ui-style components on Radix and cva,
Lucide icons, Recharts, React Router (frontend, `frontend/package.json`)

**Storage**: SQLite file at `backend/autosense.db` (SQLAlchemy). Reference data is read-only JSON in `backend/app/data/`.

**AI runtime**: Ollama at `OLLAMA_BASE_URL` (default `http://localhost:11434`), model `OLLAMA_MODEL` (default `qwen2.5:3b`),
temperature `OLLAMA_TEMPERATURE` (0.2), timeout `OLLAMA_TIMEOUT_SECONDS` (240). `LLM_MODE=mock` is for tests only.

**Testing**: Pytest (50 tests, run in mock mode against an isolated temporary database) and Vitest with React Testing
Library (25 tests). No live model is needed for the test suites.

**Target Platform**: Linux or macOS developer machine. `run.sh` is the launcher.

**Project Type**: Web application (backend API and frontend SPA), local-only

**Performance Goals**: Proposed in spec SC-006: a diagnosis under 60 seconds for 90% of runs on a CPU-only laptop

**Constraints**: AI only through local Ollama (FR-030); verified data only from the local dataset (FR-006); severity set by
rules, never by AI (FR-010); bounded AI output (FR-013); per-client rate limits (FR-029); 12-hour tokens (FR-028)

**Scale/Scope**: Single user per installation. Fleet of a few vehicles, hundreds of diagnoses. Concurrency is not a goal.

## Principles Check

*The project has no separate constitution file. The principles below come from the README section "How the AI stays
honest" and the scope rules in the README. Re-check after any change to the AI, rules, or auth code.*

| Principle | Check | Result |
|---|---|---|
| 1. Verified and hypothesis kept apart | Verified findings, matches, and causes are separate fields from `ai_hypotheses`. The UI and PDF use separate sections. | PASS (`test_mock_mode_is_clearly_identified`; frontend "separates verified information from unverified AI hypotheses") |
| 2. No invented definitions | Definitions come only from `obd2_codes.json`. The prompt tells the model about unknown codes. Output that cites an unsupplied code is dropped. | PASS (`test_unknown_code_not_invented`, `test_llm_output_is_sanitized`, `test_prompt_only_contains_verified_context`) |
| 3. Rules own safety | Severity, warnings, and inspection steps come from code and data. The LLM cannot change them. | PASS (`test_red_flag_escalates_to_critical`) |
| 4. Never a confirmed diagnosis | Confidence is capped at medium. Each result carries uncertainty text and the disclaimer. | PASS (`test_llm_output_is_sanitized`, `test_mock_mode_is_clearly_identified`) |
| 5. No made-up specifications | The prompt forbids torque values, part numbers, intervals, and prices. | PARTIAL: enforced by prompt text only. No automated test checks the model's output for these. |
| 6. Local AI only, scope discipline | Only the configured Ollama address is called. No AI key exists. No billing or account-action features. | PASS by code review. No test asserts that no other host is contacted. |
| 7. Bounded LLM use | Request timeout 240 s. Max 4 hypotheses and 3 questions. Input length limits. 20 AI requests per minute per client. Chat context of 10 messages. | PARTIAL: caps are enforced in code. Tests exist for the general limit (`test_rate_limiting`) and sign-in limit (`test_otp_attempts_are_rate_limited`). **No test covers the 20/min AI limit or the 10-message context cap.** |
| 8. Observable | Each request is logged with ID, status, and latency. Model failures are logged as warnings. Token counts are not logged. | PARTIAL: no test checks request logging or the `X-Request-ID` header. Token usage is not recorded. |
| Sign-in (spec FR-026 to FR-028) | Signed HMAC tokens, 12 h expiry, rate-limited sign-in. The one-time code is fixed. | PARTIAL: works, but **temporary**. Not ready for real users (spec Assumptions). |

## Project Structure

### Documentation (this feature)

```text
specs/001-autosense-diagnostics/
├── spec.md              # Feature specification
├── plan.md              # This file
├── research.md          # Phase 0 decisions
├── data-model.md        # Entities, fields, and rules
├── quickstart.md        # Run and validation guide
├── contracts/
│   └── autosense-api.yaml   # OpenAPI 3.1, generated from the app and post-processed
├── checklists/
│   └── requirements.md  # Spec quality checklist
└── tasks.md             # Task list (retrospective, with open items and FR coverage)
```

### Source Code (repository root)

```text
run.sh                       # setup / start / test in one command
.env.example                 # Committed template; real .env is gitignored
.gitignore
backend/
├── requirements.txt
├── app/
│   ├── main.py              # create_app(): middleware, error handlers, routers, auth dependency
│   ├── config.py            # pydantic-settings; reads the repo-root .env
│   ├── database.py          # SQLAlchemy engine, session, init_db()
│   ├── models.py            # Vehicle, DiagnosticSession, ServiceRecord, Conversation, Message
│   ├── schemas.py           # Pydantic request and response models (the API contract)
│   ├── errors.py            # {"error", "detail"} shape for HTTP, validation, and unhandled errors
│   ├── middleware.py        # Request logging and per-IP rate limiting
│   ├── routers/             # auth, vehicles, obd, diagnostics, chat, dashboard
│   ├── services/
│   │   ├── auth.py          # OTP check, HMAC tokens, require_user dependency
│   │   ├── llm.py           # OllamaClient (chat, stream, health), MockClient, get_llm()
│   │   ├── knowledge.py     # OBD lookup, code extraction, keyword retrieval over articles
│   │   ├── diagnostic_engine.py  # analyze(): verified lookups, severity rules, LLM hypotheses, sanitizing
│   │   ├── chat_service.py  # Conversation memory, grounded prompt, reply and SSE streaming
│   │   ├── health.py        # Maintenance status, recurring problems, health score
│   │   └── pdf_report.py    # ReportLab report
│   └── data/                # obd2_codes.json (69), knowledge_base.json (30), sample_vehicles.json (5)
├── scripts/init_db.py       # create tables; --seed loads sample vehicles; --reset drops tables
└── tests/                   # test_auth, test_chat, test_diagnostics, test_health_dashboard,
                             # test_knowledge, test_obd, test_platform, test_vehicles; conftest.py
frontend/
├── package.json  vite.config.ts  tsconfig.json
├── src/
│   ├── App.tsx              # Login when signed out; routes inside Layout otherwise
│   ├── pages/               # Dashboard, Vehicles, VehicleDetail, Diagnose, ObdExplorer,
│   │                        # Assistant, History (list and detail), Login
│   ├── components/          # DiagnosisView, Severity, AiStatus, VehicleForm, Layout, RichText, ui/
│   ├── lib/                 # api.ts (fetch client), auth.ts (session in localStorage), types.ts, utils.ts
│   └── test/                # auth, components, pages tests; fixtures; setup
```

**Structure Decision**: Two packages, a backend API and a frontend SPA. The backend is the only component that talks to
Ollama. The reference data is in backend JSON files so it is versioned with the code and loaded once at startup.

## Key Design Points

- **Diagnosis pipeline** (`diagnostic_engine.analyze`): (1) look up each code in the dataset, marking unknown codes
  `not_in_dataset`; (2) retrieve up to 3 articles by keyword match on the symptoms and verified code names; (3) derive
  severity, reasons, warnings, and inspection steps from codes, articles, and red-flag patterns; (4) ask the local model for
  JSON hypotheses only, over that retrieved context; (5) sanitize the output and add the uncertainty text. The result is
  saved as JSON in the diagnosis row, with the top article ID kept for recurring-problem tracking.
- **Chat flow** (`chat_service`): each turn retrieves references from the message and the previous user message, builds a
  system prompt with the rules and the references, appends the last 10 stored messages, and calls the model. The
  `/api/chat/stream` endpoint sends `meta`, then `token` events, then `done`. After the stream ends, the assistant message
  is saved, including any partial text if the model stopped early.
- **Failure handling**: an unreachable or failing model gives `unavailable` for diagnoses (verified data only) and a
  labelled fallback text for chat. Output that cannot be parsed gives `invalid_output`. None of these return a 500.
- **Authentication**: `POST /api/auth/request-otp` answers with a message that says no email or SMS is sent. `verify-otp`
  checks the fixed code and returns an HMAC-signed token with a 12-hour expiry. The `require_user` dependency guards every router except `auth`.
  The health endpoint and the auth routes are public. The frontend keeps the session in `localStorage` and attaches the token
  as a Bearer header.
- **Rate limiting** (`RateLimitMiddleware`): a sliding one-minute window per client address and bucket: auth 10, AI
  endpoints 20, everything else 120. The window is in memory and resets on restart.
- **Error shape**: every error is `{"error": code, "detail": ...}`. Validation errors list each field. Unexpected errors log
  the traceback server-side and return a generic message.
- **Mock mode**: `LLM_MODE=mock` swaps in `MockClient`. Every output that comes from it is labelled `MOCK MODE` in the API,
  UI, and PDF. Tests use `set_llm_override` with a fake model to force failures and malformed output.

## Complexity Tracking

| Violation | Why Needed | Simpler Alternative Rejected Because |
|-----------|------------|-------------------------------------|
| Data is shared by all signed-in identifiers (spec Assumptions) | v1 is a single-user local app, so per-user scoping adds work with no current benefit | Scoping every table by user is the fix before multi-user use. It is deferred deliberately, and the README says so. |
| One-time code is a fixed value (FR-027) | No email or SMS provider is configured, and the developer needs to sign in locally | Real delivery needs a mail or SMS provider, secrets, and a store for codes. That is a separate feature. |
| Reference data read from JSON, retrieved by keyword scoring, not a vector store | The corpus is 69 codes and 30 articles. Keyword scoring is deterministic and has no extra dependency. | Embeddings need a model server, a vector index, and results that vary between runs. This would weaken the "verified data only" claim. |
